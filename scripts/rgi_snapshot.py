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
from stories_snapshot import compile_stories
from facebook_stories_snapshot import compile_facebook_stories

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
    for snapshot in compile_stories(root):
        y,q=snapshot['ano'],snapshot['trimestre']
        dates=collections.defaultdict(list)
        for row in snapshot['records']:
            source=row['provenance']['source']
            record(row,'instagram-stories',source)
            dates[source].append(row['date'])
        for source,days in dates.items():
            coverage[y].append({'trimestre':q,'fonte':source,'situacao':'observado','primeiro_registro':min(days),'ultimo_registro':max(days),'coleta':snapshot['meta_coleta'] if source=='meta_stories' else snapshot['metricool_coleta'],'estado_coleta':snapshot['meta_estado'] if source=='meta_stories' else 'parcial','grupos':['instagram-stories']})
    for snapshot in compile_facebook_stories(root):
        y,q=snapshot['ano'],snapshot['trimestre']
        days=[]
        for row in snapshot['records']:
            record(row,'facebook','metricool_facebook_stories')
            days.append(row['date'])
        coverage[y].append({'trimestre':q,'fonte':'metricool_facebook_stories','situacao':'observado','primeiro_registro':min(days),'ultimo_registro':max(days),'coleta':snapshot['metricool_coleta'],'estado_coleta':'parcial','grupos':['facebook']})
    summaries=[]
    for y in sorted(coverage):
        rows=[dict(trimestre=q,rede=net,formato=fmt,fonte=source,quantidade=n) for (year,q,net,fmt,source),n in sorted(counts.items()) if year==y]
        summaries.append({'schema_version':1,'ano':y,'registros':rows,'cobertura':sorted(coverage[y],key=lambda x:(x['trimestre'],x['fonte'])),'metodologia':'Contagem de registros por rede e data de publicação. Histórico consolidado tem precedência. Stories do Instagram conciliados pelo Business ID da Meta; stories do Facebook identificados por data/hora, tipo e ocorrência (sem ID original). A fonte do Facebook não inclui republicações nem garante cobertura integral. Stories observados, sem garantia de cobertura integral. Não equivale automaticamente ao indicador IN.PDI.82.'})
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
