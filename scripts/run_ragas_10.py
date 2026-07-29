"""RAGAS eval with qwen-max + 39 docs + 1000p/200c chunking."""
import sys,os,time,json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'agent'))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'agent', '.env'))
os.environ['MODEL']='qwen-max'

from ragas import evaluate, EvaluationDataset
from ragas.metrics import faithfulness, context_recall, answer_relevancy
from ragas.llms import LangchainLLMWrapper
from ragas.embeddings import LangchainEmbeddingsWrapper
from langchain_openai import ChatOpenAI
from langchain_community.embeddings import DashScopeEmbeddings

llm_cfg = {'model':'qwen-max','api_key':os.getenv('DASHSCOPE_API_KEY'),
           'base_url':'https://dashscope.aliyuncs.com/compatible-mode/v1','temperature':0}
rl = LangchainLLMWrapper(ChatOpenAI(**llm_cfg))
re = LangchainEmbeddingsWrapper(DashScopeEmbeddings(model='text-embedding-v2',dashscope_api_key=llm_cfg['api_key']))

ms = [faithfulness, context_recall, answer_relevancy]
for m in ms: m.llm=rl
for m in ms:
    if hasattr(m,'embeddings'): m.embeddings=re

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'test', 'gov_test_ragas_10.json'),'r',encoding='utf-8') as f: cases=json.load(f)

from tools.vector_tool import search_policy_docs
from langchain_core.messages import HumanMessage
import tools.vector_tool as vt
vt._bm25_index=None;vt._bm25_registry=None;vt._milvus_instance=None

dataset=[]
llm=ChatOpenAI(**llm_cfg)
print(f'Running 10 cases with qwen-max + 39docs + 1000p/200c...')
for i,case in enumerate(cases):
    q=case['question']
    t0=time.time()
    r=search_policy_docs.invoke({'query':q,'auto_filter':True})
    ctxs=[b.split('】\n',1)[1].strip() for b in r.split('\n\n---\n\n') if '】\n' in b] or [q]
    a=llm.invoke([HumanMessage(content=f'Based on documents, answer in Chinese:\n\nDocs:\n{chr(10).join(ctxs[:3])}\n\nQ: {q}')]).content.strip()
    dataset.append({'user_input':q,'response':a,'retrieved_contexts':ctxs,'reference':case.get('reference','')})
    print(f'  [{i+1}/10] {time.time()-t0:.0f}s {q[:30]} ctxs={len(ctxs)}')

print('Evaluating...');result=evaluate(EvaluationDataset.from_list(dataset),metrics=ms)
df=result.to_pandas()
print();print('='*55);print('  RAGAS: qwen-max + 39docs + 1000p/200c + Top5')
print('='*55)
for col in ['faithfulness','context_recall','answer_relevancy']:
    if col in df.columns: print(f'  {col:25s}: {df[col].mean():.4f} ({df[col].mean()*100:.1f}%)')
from collections import defaultdict;cs=defaultdict(list)
for i,row in df.iterrows():
    for col in ['faithfulness','context_recall','answer_relevancy']:
        if col in row: cs[(cases[i]['category'],col)].append(row[col])
print();print('  By category:')
for cat in sorted(set(k[0] for k in cs)):
    f_=sum(cs.get((cat,'faithfulness'),[0]))/max(1,len(cs.get((cat,'faithfulness'),[])))
    r_=sum(cs.get((cat,'context_recall'),[0]))/max(1,len(cs.get((cat,'context_recall'),[])))
    a_=sum(cs.get((cat,'answer_relevancy'),[0]))/max(1,len(cs.get((cat,'answer_relevancy'),[])))
    print(f'  [{cat:8s}] f={f_:.3f} r={r_:.3f} a={a_:.3f}')
print('='*55)
