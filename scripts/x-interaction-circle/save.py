import sys,json,re,os,shutil
# usage: save.py <tool_output_file> <dest>
src,dst=sys.argv[1],sys.argv[2]
t=open(src,encoding='utf-8').read()
m=re.search(r'\[\.\.\. bytes .*?Full text: (\S+?\.txt)\.',t)
if m: t=open(m.group(1),encoding='utf-8').read()
i=t.index('{"'); dec=json.JSONDecoder(); obj,end=dec.raw_decode(t[i:])
json.dump(obj,open(dst,'w'),ensure_ascii=False)
meta=obj.get('meta',{}); d=obj.get('data',[])
print('n',len(d),'next',meta.get('next_token'),'oldest',d[-1].get('created_at') if d and isinstance(d[-1],dict) else '')
print(t[i+end:][:300])
