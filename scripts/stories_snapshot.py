#!/usr/bin/env python3
"""Compile published story inventory and Metricool business IDs, without summing duplicates."""
import argparse
import collections
import datetime as dt
import json
import pathlib
import re
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
ZONE = ZoneInfo('America/Sao_Paulo')
def read(path): return json.loads(path.read_text(encoding='utf-8'))
def period(date): return date.year, (date.month-1)//3+1
def number(value): return value if type(value) is int and 0 <= value <= 9007199254740991 else None

def compile_stories(root=ROOT):
    data=root/'historico/data'
    consolidated=set(read(data/'manifest.json')['periods'])
    inventory=read(root/'dados/stories.json')
    if inventory['schema_version']!=1 or inventory['source']['provider']!='meta_graph_api':
        raise ValueError('Inventário Meta incompatível')
    rows={}
    def base(id,date,published,source):
        y,q=period(date)
        return dict(id=id,group='instagram-stories',network='instagram',date=str(date),published_at=published,
                    year=y,quarter=q,period=f'{y} Q{q}',format='story',source_format='Story do Instagram',
                    title='',url='',metrics={k:None for k in ('views','reach','likes','replies','navigation','profile_visits','follows','impressions','organic_reach')},
                    provenance={'source':source})
    for id,s in inventory['stories'].items():
        if id!=s['id'] or not re.fullmatch(r'\d+',id): raise ValueError('ID Meta inválido')
        date=dt.date.fromisoformat(s['publication_date_brt'])
        row=base(id,date,s['published_at'],'meta_stories')
        # Latest confirmed metric independently, never an unavailable or fabricated zero.
        for snapshot in sorted(s['snapshots'],key=lambda x:x['collected_at']):
            for k in ('views','reach'):
                m=snapshot['metrics'].get(k,{})
                if m.get('status')=='confirmed' and number(m.get('value')) is not None:
                    row['metrics'][k]=m['value']
        rows[id]=row
    collection={}
    for p in sorted(data.glob('metricool-stories-*-q*.json')):
        m=re.fullmatch(r'metricool-stories-(\d{4})-q([1-4])\.json',p.name)
        if not m: continue
        y,q=map(int,m.groups())
        doc=read(p)
        if doc['schema_version']!=1 or doc['source']!='Metricool': raise ValueError('Snapshot Metricool stories inválido')
        collection[y,q]=str(dt.date.fromisoformat(doc['collected_on']))
        ids=set()
        for s in doc['rows']:
            id=s['id']
            if not isinstance(id,str) or not re.fullmatch(r'\d+',id) or id in ids: raise ValueError('Business ID inválido/repetido')
            ids.add(id)
            stamp=dt.datetime.strptime(s['timestamp_utc'],'%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)
            date=stamp.astimezone(ZONE).date()
            if period(date)!=(y,q): raise ValueError('Story Metricool fora do trimestre civil')
            if id not in rows:
                rows[id]=base(id,date,stamp.isoformat(),'metricool_stories')
                rows[id]['provenance']['date_estimated_from_metricool']=True
            elif rows[id]['date']!=str(date):
                # Identity is stable, but use the authoritative Meta publication date.
                pass
            row=rows[id]
            row['provenance']['metricool']=True
            for k in ('impressions','organic_reach','replies'):
                row['metrics'][k]=number(s.get(k))
            nav=[number(s.get(k)) for k in ('exits','taps_back','taps_forward')]
            # Other navigation actions may not be returned by Metricool: no total inferred.
            row['provenance']['navigation_available']=dict(zip(('exits','taps_back','taps_forward'),nav))
    grouped=collections.defaultdict(list)
    for row in rows.values():
        if row['period'] not in consolidated:
            grouped[row['year'],row['quarter']].append(row)
    last=inventory['runs'][-1] if inventory['runs'] else {}
    return [dict(schema_version=1,ano=y,trimestre=q,meta_coleta=last.get('finished_at'),
             meta_estado=last.get('status'),metricool_coleta=collection.get((y,q)),
             records=sorted(rs,key=lambda r:(r['date'],r['id'])))
            for (y,q),rs in sorted(grouped.items())]

def sql(snapshots):
    if not snapshots: raise ValueError('Nenhum story para sincronizar')
    values=[]
    for s in snapshots:
        j=json.dumps(s,ensure_ascii=False,separators=(',',':')).replace("'","''")
        values.append(f"({s['ano']},{s['trimestre']},'{j}'::jsonb)")
    return "insert into public.metricas_stories_resumos(ano,trimestre,resumo) values "+','.join(values)+" on conflict(ano,trimestre) do update set resumo=excluded.resumo,sincronizado_em=now() where metricas_stories_resumos.resumo is distinct from excluded.resumo;"

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--sql',action='store_true'); a=p.parse_args()
    result=compile_stories(); print(sql(result) if a.sql else json.dumps(result,ensure_ascii=False))
