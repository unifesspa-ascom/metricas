#!/usr/bin/env python3
"""Read only published files and produce bounded, reproducible RGI counts, by source.
Usage: python scripts/rgi_snapshot.py --sql (read-only inputs; prints an UPSERT).
No campaign/unique reach estimation or official IN.PDI.82 total is inferred.
"""
import argparse
import collections
import datetime as dt
import json
import pathlib
import re

ROOT=pathlib.Path(__file__).resolve().parents[1]
GROUPS={'facebook':'facebook','instagram-posts':'instagram','instagram-stories':'instagram'}
LABELS={'image':'Imagem','carousel':'Carrossel','reel':'Reel','video':'Vídeo','album':'Álbum','link':'Link','text':'Texto','story':'Story','unknown':'Não informado'}
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def quarter(date): return (date.month-1)//3+1
def compile_all(root=ROOT):
    data=root/'historico/data'
    manifest=read(data/'manifest.json')
    consolidated=set(manifest['periods'])
    counts=collections.Counter()
    coverage=collections.defaultdict(list)
    seen=set()
    def record(row,group,source):
        date=dt.date.fromisoformat(row['date'])
        if row['network']!=GROUPS[group] or row['group']!=group or row['year']!=date.year or row['quarter']!=quarter(date) or not isinstance(row['id'],str) or not row['id']:
            raise ValueError('Registro incompatível com o grupo/período')
        key=(row['network'],row['id'])
        if key in seen: raise ValueError('ID repetido na rede; examinar antes de consolidar')
        seen.add(key)
        fmt=row.get('format','unknown')
        if fmt not in LABELS: fmt='unknown'
        counts[(date.year,quarter(date),GROUPS[group],fmt,source)]+=1
    for group in GROUPS:
        doc=read(data/(group+'.json'))
        if doc['schema_version']!=1 or doc['source_sha256']!=manifest['source']['sha256']: raise ValueError('Fonte histórica incompatível')
        for row in doc['records']:
            if f"{row['year']} Q{row['quarter']}" not in consolidated: raise ValueError('Período histórico não consolidado')
            record(row,group,'historico')
    for period in sorted(consolidated):
        y,q=map(int,period.replace('Q','').split())
        coverage[y].append({'trimestre':q,'fonte':'historico','situacao':'consolidado','grupos':list(GROUPS)})
    for path in sorted(data.glob('metricool-publicacoes-*-q*.json')):
        m=re.fullmatch(r'metricool-publicacoes-(\d{4})-q([1-4])\.json',path.name)
        if not m: continue
        y,q=map(int,m.groups())
        if f'{y} Q{q}' in consolidated: continue # the official consolidated source takes precedence
        j=read(path)
        start=dt.date.fromisoformat(j['start']); end=dt.date.fromisoformat(j['end']); collection=dt.date.fromisoformat(j['collected_on'])
        if j['schema_version']!=1 or j['source']!='Metricool' or (start.year,quarter(start),start.day,start.month)!=(y,q,1,3*q-2) or (end.year,quarter(end))!=(y,q) or not start<=end<=collection: raise ValueError('Snapshot trimestral incompatível')
        for group in ('facebook','instagram-posts'):
            for row in j['records'][group]:
                if not start.isoformat()<=row['date']<=end.isoformat(): raise ValueError('Data fora do snapshot')
                record(row,group,'metricool')
        coverage[y].append({'trimestre':q,'fonte':'metricool','situacao':'parcial','inicio':str(start),'fim':str(end),'coleta':str(collection),'grupos':['facebook','instagram-posts']})
    inventory=read(root/'dados/stories.json')
    if inventory['schema_version']!=1 or inventory['source']['provider']!='meta_graph_api': raise ValueError('Inventário Meta incompatível')
    dates=collections.defaultdict(list)
    for id,story in inventory['stories'].items():
        date=dt.date.fromisoformat(story['publication_date_brt'])
        q=quarter(date)
        if f'{date.year} Q{q}' in consolidated: continue
        record({'date':str(date),'year':date.year,'quarter':q,'network':'instagram','group':'instagram-stories','format':'story','id':str(story['id'])},'instagram-stories','meta_stories')
        dates[date.year,q].append(str(date))
    last=inventory['runs'][-1] if inventory['runs'] else {}
    for (y,q),days in dates.items():
        coverage[y].append({'trimestre':q,'fonte':'meta_stories','situacao':'observado','primeiro_registro':min(days),'ultimo_registro':max(days),'coleta':last.get('finished_at'),'estado_coleta':last.get('status'),'grupos':['instagram-stories']})
    summaries=[]
    for y in sorted(coverage):
        rows=[dict(trimestre=q,rede=net,formato=fmt,fonte=source,quantidade=n) for (year,q,net,fmt,source),n in sorted(counts.items()) if year==y]
        summaries.append({'schema_version':1,'ano':y,'registros':rows,'cobertura':sorted(coverage[y],key=lambda x:(x['trimestre'],x['fonte'])),'metodologia':'Contagem de IDs distintos por rede e data de publicação. Histórico consolidado tem precedência. Metricool: feed e reels, sem stories. Meta: stories observados, sem garantia de cobertura integral. Não equivale automaticamente ao indicador IN.PDI.82.'})
    return summaries
def sql(summaries):
    rows=[]
    for s in summaries:
        value=json.dumps(s,ensure_ascii=False,separators=(',',':')).replace("'","''")
        rows.append(f"({s['ano']},'{value}'::jsonb)")
    return "insert into public.metricas_rgi_resumos(ano,resumo) values "+','.join(rows)+" on conflict(ano) do update set resumo=excluded.resumo,sincronizado_em=now() where metricas_rgi_resumos.resumo is distinct from excluded.resumo;"
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--sql',action='store_true'); a=p.parse_args()
    result=compile_all(); print(sql(result) if a.sql else json.dumps(result,ensure_ascii=False,indent=2))
