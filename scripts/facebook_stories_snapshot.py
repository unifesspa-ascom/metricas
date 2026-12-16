#!/usr/bin/env python3
"""Count observed Facebook stories from Metricool, without inventing platform IDs or insights."""
import argparse
import collections
import datetime as dt
import json
import pathlib
import re

ROOT=pathlib.Path(__file__).resolve().parents[1]
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def quarter(d): return (d.month-1)//3+1

def compile_facebook_stories(root=ROOT):
    data=root/'historico/data'
    consolidated=set(read(data/'manifest.json')['periods'])
    snapshots=[]
    for path in sorted(data.glob('metricool-facebook-stories-*-q*.json')):
        match=re.fullmatch(r'metricool-facebook-stories-(\d{4})-q([1-4])\.json',path.name)
        if not match: continue
        y,q=map(int,match.groups())
        if f'{y} Q{q}' in consolidated: continue
        doc=read(path)
        if doc['schema_version']!=1 or doc['source']!='Metricool': raise ValueError('Snapshot Facebook incompatível')
        collected=dt.date.fromisoformat(doc['collected_on'])
        counts=collections.Counter()
        records=[]
        for s in doc['rows']:
            day=dt.date.fromisoformat(s['date']); reported=s['timestamp_reported']; media=s['media_type']
            if not isinstance(reported,str) or not re.fullmatch(r'\d{14}',reported): raise ValueError('Horário inválido')
            stamp=dt.datetime.strptime(reported,'%Y%m%d%H%M%S')
            if day!=stamp.date() or day>collected or (day.year,quarter(day))!=(y,q): raise ValueError('Story fora do período')
            if media not in ('photo','video','unknown'): raise ValueError('Formato inválido')
            key=(reported,media); counts[key]+=1
            # Multiplicity is kept if distinct observations share a timestamp/type.
            id=f'fb-story-{reported}-{media}-{counts[key]}'
            records.append(dict(id=id,group='facebook',network='facebook',date=str(day),published_at=stamp.isoformat(),
              year=y,quarter=q,period=f'{y} Q{q}',format='story',source_format={'photo':'Story · foto','video':'Story · vídeo','unknown':'Story · formato não informado'}[media],title='',url='',
              metrics={k:None for k in ('views','reach','impressions','reactions','comments','shares','clicks','replies')},
              provenance={'source':'metricool_facebook_stories','media_type':media,'id_kind':'synthetic_timestamp_type_occurrence','timezone':'not_confirmed'}))
        if records:
            snapshots.append(dict(schema_version=1,ano=y,trimestre=q,metricool_coleta=str(collected),records=sorted(records,key=lambda r:(r['date'],r['id']))))
    return snapshots

def sql(snapshots):
    if not snapshots: raise ValueError('Nenhum story do Facebook para sincronizar')
    values=[]
    for s in snapshots:
        j=json.dumps(s,ensure_ascii=False,separators=(',',':')).replace("'","''")
        values.append(f"({s['ano']},{s['trimestre']},'{j}'::jsonb)")
    return "insert into public.metricas_facebook_stories_resumos(ano,trimestre,resumo) values "+','.join(values)+" on conflict(ano,trimestre) do update set resumo=excluded.resumo,sincronizado_em=now() where metricas_facebook_stories_resumos.resumo is distinct from excluded.resumo;"

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--sql',action='store_true'); a=p.parse_args()
    result=compile_facebook_stories(); print(sql(result) if a.sql else json.dumps(result,ensure_ascii=False))
