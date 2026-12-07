"""Offline contracts using the real installed LiteLLM classes, never a provider."""
import asyncio
from dataclasses import replace
from importlib.util import find_spec
import inspect
import os
import socket
import threading
import unittest
from unittest.mock import patch
from token_guard.core import Invalid, Price
from token_guard.ledger import Ledger
from token_guard.litellm_adapter import make_logger, read_usage


class NormalizeTests(unittest.TestCase):
    def test_missing_usage(self):
        for response in [None, {}, {'usage': None}, {'usage': {'prompt_tokens': -1}}]:
            with self.assertRaises(Invalid): read_usage(response)

    def test_unknown_cache_preserved(self):
        self.assertIsNone(read_usage({'usage': {'prompt_tokens': 3, 'completion_tokens': 2}}).cached_tokens)

    def test_ambiguous_cache(self):
        with self.assertRaises(Invalid):
            read_usage({'usage': dict(prompt_tokens=3, completion_tokens=2, cache_read_input_tokens=2)})

    def test_cache_creation_rejected(self):
        with self.assertRaises(Invalid):
            read_usage({'usage': dict(prompt_tokens=3, completion_tokens=2, cache_creation_input_tokens=2)})

    def test_audio_rejected(self):
        with self.assertRaises(Invalid):
            read_usage({'usage': dict(prompt_tokens=3, completion_tokens=2, prompt_tokens_details={'audio_tokens': 2})})

    def test_bad_total(self):
        with self.assertRaises(Invalid):
            read_usage({'usage': dict(prompt_tokens=3, completion_tokens=2, total_tokens=6)})


@unittest.skipUnless(find_spec('litellm'), 'optional pinned LiteLLM not installed')
class LiteLLMContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # No ambient provider credentials or .env discovery. No outbound sockets.
        safe_env = {k: v for k, v in os.environ.items() if k.upper() in {'SYSTEMROOT', 'WINDIR', 'PATH', 'TEMP', 'TMP'}}
        safe_env['LITELLM_LOCAL_MODEL_COST_MAP'] = 'True'
        cls.env = patch.dict(os.environ, safe_env, clear=True)
        cls.env.start()
        import litellm
        cls.litellm = litellm
        original_connect = socket.socket.connect
        def connect(sock, address):
            if isinstance(address, tuple) and address[0] in {'127.0.0.1', '::1'}:
                return original_connect(sock, address)
            raise AssertionError('outbound network forbidden in offline tests')
        cls.sockets = patch('socket.socket.connect', new=connect)
        cls.sockets.start()

    @classmethod
    def tearDownClass(cls):
        cls.sockets.stop()
        cls.env.stop()

    def setUp(self):
        self.l = Ledger(':memory:')
        self.addCleanup(self.l.close)
        self.p = Price('gpt-4o', 'contract-test-only', '2', '8', '1')
        self.logger = make_logger(self.l, {(self.p.model, self.p.revision): self.p})
        self.m = dict(event_id='request-1', manifest_sha256='a'*64, workflow='w', policy='p', task='t', attempt=0,
                      model='gpt-4o', price_revision=self.p.revision, verifier='v', explicit_attempts=True,
                      overhead=dict(verification=None, human=None, tools=None, infrastructure=None))
        self.kw = dict(model='gpt-4o', litellm_params={'metadata': {'token_guard': self.m}})
        self.response = self.litellm.ModelResponse(model='gpt-4o', usage=dict(prompt_tokens=10, completion_tokens=2,
                                                  total_tokens=12, prompt_tokens_details={'cached_tokens': 0}))

    def test_real_custom_logger_signature(self):
        from litellm.integrations.custom_logger import CustomLogger
        self.assertIsInstance(self.logger, CustomLogger)
        for name in ['log_success_event', 'log_failure_event', 'async_log_success_event', 'async_log_failure_event']:
            self.assertEqual(list(inspect.signature(getattr(CustomLogger, name)).parameters),
                             ['self', 'kwargs', 'response_obj', 'start_time', 'end_time'])

    def test_sync_success_real_model_response(self):
        self.logger.log_success_event(self.kw, self.response, None, None)
        e = self.l.events()[0]
        self.assertEqual(e.provider_cost, '0.000036')
        self.assertEqual(e.verification, 'incomplete')
        self.assertFalse(e.terminal)

    def test_failure_unknown_is_not_zero(self):
        self.logger.log_failure_event(self.kw, None, None, None)
        e = self.l.events()[0]
        self.assertIsNone(e.provider_cost)
        self.assertIsNone(e.usage)

    def test_async_hooks(self):
        asyncio.run(self.logger.async_log_success_event(self.kw, self.response, None, None))
        self.m['event_id'] = 'request-2'
        asyncio.run(self.logger.async_log_failure_event(self.kw, None, None, None))
        self.assertEqual(len(self.l.events()), 2)

    def test_missing_price_unknown(self):
        logger = make_logger(self.l, {})
        logger.log_success_event(self.kw, self.response, None, None)
        self.assertIsNone(self.l.events()[0].provider_cost)

    def test_bad_usage_unknown(self):
        self.logger.log_success_event(self.kw, {'usage': {'prompt_tokens': -3}}, None, None)
        self.assertIsNone(self.l.events()[0].usage)

    def test_no_content_persisted(self):
        self.kw['messages'] = [{'content': 'DO-NOT-STORE-THIS'}]
        self.kw['api_key'] = 'DO-NOT-STORE-THIS'
        self.logger.log_success_event(self.kw, self.response, None, None)
        self.assertNotIn('DO-NOT-STORE-THIS', str(self.l.events()[0].to_dict()))

    def test_duplicate_callback_idempotent(self):
        for _ in range(2): self.logger.log_success_event(self.kw, self.response, None, None)
        self.assertEqual(len(self.l.events()), 1)

    def test_stream_rejected(self):
        with self.assertRaises(Invalid): self.logger.log_success_event(dict(self.kw, stream=True), self.response, None, None)

    def test_hidden_retries_rejected(self):
        self.m['explicit_attempts'] = False
        with self.assertRaises(Invalid): self.logger.log_success_event(self.kw, self.response, None, None)

    def test_other_version_rejected(self):
        with patch('token_guard.litellm_adapter.version', return_value='999.0'):
            with self.assertRaises(Invalid): make_logger(self.l, {})

    def test_sdk_mock_dispatches_real_callback(self):
        observed = threading.Event()
        failures = []
        original = self.logger.log_success_event
        def capture(*args, **kwargs):
            try:
                original(*args, **kwargs)
            except Exception as exc:
                failures.append(exc)
            finally:
                observed.set()
        self.logger.log_success_event = capture
        old_callbacks = self.litellm.callbacks
        try:
            self.litellm.callbacks = [self.logger]
            # SDK mock path: no credential, network request or paid usage.
            self.litellm.completion(model='gpt-4o', messages=[{'role': 'user', 'content': 'synthetic contract fixture'}],
                                    mock_response=self.response, metadata={'token_guard': self.m}, num_retries=0)
            self.assertTrue(observed.wait(10), 'SDK did not invoke logger')
            self.assertEqual(failures, [])
            self.assertEqual(len(self.l.events()), 1)
        finally:
            self.litellm.callbacks = old_callbacks


if __name__ == '__main__': unittest.main()
