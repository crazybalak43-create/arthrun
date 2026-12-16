"""Pinned upstream price-component comparison on invented flat-text inputs.

Requires Node and TypeScript. Downloads verified source into temporary storage;
does not redistribute competitor source or run either full product.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import types
from urllib.request import urlopen

SOURCES = [
    ('BerriAI/litellm','00dcb768356a6d8c8fdfb840bd59c10a812be530',
     'litellm/cost/shared/custom_pricing.py','830ac2ec3c714e0ee0eb8c9122485e42a1544e69'),
    ('langfuse/langfuse','c633a99bafdea6bc6936357057ebec6f5fa4bada',
     'packages/shared/src/server/pricing-tiers/calculateModelUsageCosts.ts','1569b31d3d74f14b2a1f7c1a2adc22371e4925b8')]
RUNNER = r'''
const fs=require('fs'),vm=require('vm');
const ts=require(process.argv[1]);
const src=fs.readFileSync(process.argv[2],'utf8');
const ast=ts.createSourceFile('source.ts',src,ts.ScriptTarget.Latest,true);
const names=new Set(['TTL_CACHE_CREATION_USAGE_TYPES','AGGREGATE_CACHE_CREATION_USAGE_TYPES','TTL_CACHE_WRITE_USAGE_TYPES','AGGREGATE_CACHE_WRITE_USAGE_TYPES']);
const nodes=ast.statements.filter(s=>(ts.isVariableStatement(s)&&s.declarationList.declarations.some(d=>names.has(d.name.getText(ast))))||(ts.isFunctionDeclaration(s)&&s.name?.text==='calculateInferredCosts'));
if(nodes.length!==5)throw Error('unexpected upstream shape');
const code=ts.transpileModule(nodes.map(s=>s.getText(ast)).join('\n'),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
const context=vm.createContext({});vm.runInContext(code+'\nthis.calc=calculateInferredCosts;',context);
const cases=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(cases.map(c=>context.calc(c.usage,{prices:Object.fromEntries(Object.entries(c.rates).map(([k,v])=>[k,{mul:n=>({toNumber:()=>Number(v)*n/1e6})}]))}))));
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources',type=Path,help='Optional directory of already fetched, blob-verified sources')
    parser.add_argument('--typescript',required=True,help='Path to installed TypeScript package')
    args=parser.parse_args()
    from decimal import Decimal as D
    from token_guard.tariff_gate import tariff_compare
    with tempfile.TemporaryDirectory() as tmp:
        root=args.sources or Path(tmp)
        for repo,rev,path,sha in SOURCES:
            target=root/Path(path).name
            if args.sources is None:
                target.write_bytes(urlopen(f'https://raw.githubusercontent.com/{repo}/{rev}/{path}',timeout=30).read())
            raw=target.read_bytes()
            assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==sha,'source blob mismatch'
        # Type annotation shim only; execute the verified helper without editing it.
        old={n:sys.modules.get(n) for n in ('litellm','litellm.utils')}
        pkg=types.ModuleType('litellm');util=types.ModuleType('litellm.utils');util.CostPerToken=dict
        sys.modules.update({'litellm':pkg,'litellm.utils':util})
        try:
            spec=importlib.util.spec_from_file_location('verified_custom_pricing',root/'custom_pricing.py')
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        finally:
            for n,value in old.items():
                if value is None:sys.modules.pop(n,None)
                else:sys.modules[n]=value
        lite=module.cost_per_token_custom_pricing_helper
        keys=('input','output','read','write')
        lk=dict(zip(keys,('input_cost_per_token','output_cost_per_token','cache_read_input_token_cost','cache_creation_input_token_cost')))
        fk=dict(zip(keys,('input','output','input_cached','input_cache_creation')))
        queries=[];lite_values=[];exact=[]
        def price(usage,rates):
            q,o,r,w=usage; buckets=dict(zip(keys,(q-r-w,o,r,w)))
            queries.append(dict(usage={fk[k]:v for k,v in buckets.items()},rates={fk[k]:v for k,v in rates.items()}))
            lite_values.append(sum(lite(prompt_tokens=q,completion_tokens=o,cached_tokens=r,cache_creation_tokens=w,
                custom_cost_per_token={lk[k]:float(v)/1e6 for k,v in rates.items()})))
            exact.append(sum(D(v)*D(rates[k]) for k,v in buckets.items())/1000000 if set(rates)==set(keys) else None)
        rng=random.Random(160126)
        for _ in range(200):
            q=rng.randrange(100,100000);r=rng.randrange(q+1);w=rng.randrange(q-r+1)
            price((q,rng.randrange(1000),r,w),dict(zip(keys,('1','2','0.2','1.7'))))
        # Differing input information: native point helpers lack uncertain cache
        # prices. The interval rule receives independently supplied bounds.
        price((100000,10000,0,0),{'input':'1','output':'2'})
        price((90000,10000,0,80000),{'input':'1','output':'2'})
        # Equally informed wrappers evaluate every possible endpoint.
        for write in ('1.5','2'):
            for usage in ((100000,10000,0,0),(90000,10000,0,80000)):
                price(usage,dict(zip(keys,('1','2','0.2',write))))
        proc=subprocess.run(['node','-e',RUNNER,str(Path(args.typescript).resolve()),str((root/'calculateModelUsageCosts.ts').resolve())],
            input=json.dumps(queries),capture_output=True,text=True,check=True)
        lf=[x['total_cost'] for x in json.loads(proc.stdout)]
        assert len(lf)==len(lite_values)==206
        for i,value in enumerate(exact):
            if value is not None:
                assert abs(lite_values[i]-float(value))<1e-12 and abs(lf[i]-float(value))<1e-12
        c=dict(tasks=['t'],baseline='b',candidate='c',minimum_savings='0.01',scope_reference='invented',
               tariffs={'shared':dict(reference='invented-external-bounds',rates={k:dict(lower=lo,upper=hi) for k,lo,hi in [('input','1','1'),('output','2','2'),('read','0.2','0.2'),('write','1.5','2')]})},
               attempts=[dict(id=p,policy=p,task='t',attempt=0,tariff='shared',prompt=q,output=10000,read=0,write=w,overhead_usd='0',terminal=True,outcome='passed') for p,q,w in [('b',100000,0),('c',90000,80000)]])
        verdict=tariff_compare(c)['status']
        for values in (lite_values,lf):
            assert all(values[i+1]>.99*values[i] for i in (202,204))
        assert verdict=='conditional_fail'
        print(json.dumps(dict(sources=[dict(repository=r,commit=v,path=p,git_blob=s) for r,v,p,s in SOURCES],
            known_price_synthetic_controls=200,known_price_matches_each=200,tolerance_usd='1e-12',
            uncertain_case=dict(baseline_point_usd=lite_values[200],litellm_candidate_point_usd=lite_values[201],
                langfuse_candidate_point_usd=lf[201],interval_decision=verdict,equal_information_endpoint_wrappers_match=True),
            limitations='flat-text pricing components only; type-name shim and extracted TypeScript function with Number arithmetic adapter; no catalog, tiering, SDK, storage, invoice, customer savings or overall superiority claim'),indent=2))


if __name__=='__main__':main()
