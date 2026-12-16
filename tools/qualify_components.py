"""Real SDKs against loopback mock services; never contacts a model provider.

This tests physical-send registration and Langfuse OTLP metadata transport. The
collector is a mock, not a Langfuse server/export or a LiteLLM gateway deployment.
"""
import importlib.metadata
import json
import os
from pathlib import Path
import socket
import sqlite3
import tempfile
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Remove ambient credentials and disable remote cost-map fetch before SDK import.
for key in list(os.environ):
    if any(word in key.upper() for word in ('API_KEY','SECRET','TOKEN','LANGFUSE','OTEL_')):
        del os.environ[key]
os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = 'True'
os.environ['LITELLM_TELEMETRY'] = 'False'
os.environ['NO_PROXY'] = '127.0.0.1,localhost'
from token_guard.attempt_capture import AttemptCapture, split_row
from token_guard.global_budget import GlobalBudget
from token_guard.correlation import ATTESTATION
import litellm
from langfuse import Langfuse
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest


def main():
    connect = socket.socket.connect
    def local_only(sock, address):
        if isinstance(address, tuple) and address[0] in ('127.0.0.1','::1'):
            return connect(sock,address)
        raise RuntimeError('external network forbidden during component qualification')
    socket.socket.connect = local_only
    physical, exported = [], []
    with tempfile.TemporaryDirectory() as scratch:
        dbpath = Path(scratch)/'capture.db'
        template = dict(native={}, trace_estimate_prices=[], tariff_bindings=[], tariffs={},
                        tasks={'t':dict(input_sha256='a'*64,label_revision='v1',verifier='v1')},
                        baseline='b',candidate='c',minimum_savings='0.01',scope_reference='synthetic',minimum_verified_successes=1)
        binding = dict(reference='synthetic',attestation=ATTESTATION,gateway_path=['metadata','arthrun_attempt'],
                       observation_path=['metadata','arthrun_attempt'],model_aliases=[dict(provider='mock',model='mock',revision='v1',gateway_model='mock',langfuse_model='mock')])
        capture = AttemptCapture.create(dbpath,template,binding)
        budget = GlobalBudget.create(Path(scratch)/'budget.db','1')

        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                raw=self.rfile.read(int(self.headers.get('Content-Length','0')))
                if self.path.endswith('/v1/traces'):
                    import gzip
                    if self.headers.get('Content-Encoding')=='gzip': raw=gzip.decompress(raw)
                    message=ExportTraceServiceRequest.FromString(raw)
                    for resource in message.resource_spans:
                        for scope in resource.scope_spans:
                            for span in scope.spans:
                                exported.append({a.key:a.value.string_value for a in span.attributes})
                    self.send_response(200);self.end_headers();self.wfile.write(b'');return
                assert self.path=='/v1/chat/completions',self.path
                attempt=self.headers['X-Arthrun-Attempt']
                with closing(sqlite3.connect(dbpath)) as db:
                    assert db.execute('SELECT 1 FROM starts WHERE id=?',(attempt,)).fetchone()
                physical.append(attempt)
                failed=attempt=='c0'
                data={'error':{'message':'synthetic failure','type':'server_error','code':'mock'}} if failed else dict(
                    id='request-'+attempt,object='chat.completion',created=1,model='mock',
                    choices=[dict(index=0,message=dict(role='assistant',content='invented'),finish_reason='stop')],
                    usage=dict(prompt_tokens=1000,completion_tokens=10,total_tokens=1010,prompt_tokens_details={'cached_tokens':0}))
                self.send_response(500 if failed else 200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(data).encode())

        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base='http://127.0.0.1:'+str(server.server_port)
        client=Langfuse(public_key='pk-lf-test',secret_key='mock',base_url=base,flush_at=1,otel_compression='none')
        try:
            for attempt,policy,ordinal,terminal in [('b0','b',0,True),('c0','c',0,False),('c1','c',1,True)]:
                row=dict(physical=dict(attempt=attempt,provider='mock',account='test',model='mock',revision='v1',trace_id='trace-'+policy),
                         evidence=dict(policy=policy,task='t',attempt=ordinal,runtime_sha256='a'*64,label_revision='v1',verifier='v1'))
                # Two ledgers are intentionally separate. Any crash between these
                # commits retains an unresolved reservation; there is no release.
                budget.reserve(attempt,'0.01',bounds_verified=True)
                capture.begin(row)
                failed=False
                with client.start_as_current_observation(name='synthetic-attempt',as_type='generation',model='mock',metadata={'arthrun_attempt':attempt}):
                    try:
                        response=litellm.completion(model='openai/mock',api_key='mock',api_base=base+'/v1',
                            messages=[{'role':'user','content':'invented'}],num_retries=0,timeout=10,
                            extra_headers={'X-Arthrun-Attempt':attempt})
                        assert response.usage.prompt_tokens==1000
                    except litellm.InternalServerError:
                        failed=True
                assert failed==(attempt=='c0')
                capture.finish(attempt,dict(request='request-'+attempt,zero_cost_verified=False,gateway_status='failure' if failed else 'success',
                    overhead=dict(verification='0',human='0',tools='0',infrastructure='0'),terminal=terminal,outcome='passed' if terminal else 'incomplete'))
                # Mock provider tariff, not actual purchased expenditure.
                budget.settle(attempt,'0.00102')
            client.flush()
            client.shutdown()
            seal=capture.seal()
            assert physical==['b0','c0','c1'],physical
            tags=[json.loads(attrs['langfuse.observation.metadata.arthrun_attempt'])
                  for attrs in exported if 'langfuse.observation.metadata.arthrun_attempt' in attrs]
            assert len(exported)==3
            assert set(tags)==set(physical),(len(exported),set(tags))
            assert capture.snapshot(expected_seal=seal)[2]['physical_attempts']==3
            print(json.dumps(dict(litellm=importlib.metadata.version('litellm'),langfuse=importlib.metadata.version('langfuse'),
                physical_http_sends=len(physical),registered_before_send=True,explicit_failed_attempts=1,automatic_retries=0,
                langfuse_exported_spans=len(exported),correlations_transported=sorted(set(tags)),unresolved=capture.status()['unresolved'],
                scope='real SDKs, local mock HTTP and OTLP collector; no gateway or Langfuse server/export qualification',model_api_usd='0'),indent=2))
        finally:
            server.shutdown();server.server_close();socket.socket.connect=connect


if __name__=='__main__':main()
