#!/usr/bin/env python3
"""Append primary-source verified December bibliography-only papers P03 and P04."""
from __future__ import annotations
import argparse,csv,hashlib,io,json
from pathlib import Path
from curated_schema import PAPERS_COLUMNS,PAPER_TAXONOMY_COLUMNS,VENUE_ALIAS_COLUMNS
from paper_exclusions import normalized_title_year_key
ROOT=Path(__file__).resolve().parents[1];CURATED=ROOT/'data/curated';STAMP='2026-12-19T00:00:00Z'
ITEMS=[
 dict(key='P03',title='PatchDPS: Patch-Wise Dual-Perturbation Sensitivity for Training-Free AI-Generated Image Detection',year='2027',authors='Thinh-Phat Vo; Dang-Khoa Mai; Minh-Triet Tran; Trong-Le Do',venue='International Conference on Neural Information Processing',venue_id='venue:iconip',venue_acronym='ICONIP',venue_type='conference',venue_track='main',doi='10.1007/978-981-92-8233-3_20',paper_url='https://link.springer.com/chapter/10.1007/978-981-92-8233-3_20',publication_type='conference',publication_status='published',abstract='Training-free AI-generated image detection based on patch-wise sensitivity to high-frequency attenuation and Gaussian-noise perturbations.',tasks='detection',image_scopes='fully_generated',research_types='method',sources=['https://link.springer.com/chapter/10.1007/978-981-92-8233-3_20','https://link.springer.com/book/10.1007/978-981-92-8233-3?page=2','https://www.fit.hcmus.edu.vn/vn/Default.aspx?id=17578&tabid=1102'],details={'conference_event_year':2026,'formal_citation_year':2027,'proceedings_part':'VI','series':'Communications in Computer and Information Science','volume':'3198','pages':'285-299','affiliations':'unresolved; bibliography-only'}),
 dict(key='P04',title='Stability-Weighted Direction Regularization Disentangles Generator Shortcuts from Detection Signal',year='2026',authors='Jang-Ho Choi; Seongho Kim; Jaehyun Choi; Dahye Kim; Sungwon Yi; Eunho Yang',venue='Advances in Neural Information Processing Systems',venue_id='venue:neurips',venue_acronym='NeurIPS',venue_type='conference',venue_track='main',doi='',paper_url='https://openreview.net/forum?id=2VpqRkpXM9',publication_type='conference',publication_status='accepted',abstract='StaR regularizes unstable generator-discriminative feature directions during training to improve real-versus-generated image detection across unseen generators.',tasks='detection',image_scopes='fully_generated',research_types='method',sources=['https://openreview.net/forum?id=2VpqRkpXM9','https://neurips.cc/Downloads/2026','https://ksp.etri.re.kr/ksp/article/read?id=74146'],details={'formal_proceedings':'unverified','affiliations':'author-specific manuscript affiliations unresolved; bibliography-only'})]

def read(name):
 with (CURATED/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def pid(p):return 'curated:'+hashlib.sha256(normalized_title_year_key(p).encode()).hexdigest()[:20]
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--apply',action='store_true');args=ap.parse_args()
 before={n:read(n) for n in ['papers.csv','paper_taxonomy.csv','paper_exclusions.csv']}
 venue_aliases=read('venue_aliases.csv')
 assert not any(row['venue_id']=='venue:iconip' or row['alias']==ITEMS[0]['venue'] for row in venue_aliases), 'ICONIP venue alias already exists'
 public=json.loads((ROOT/'web/data/public_preview_papers.json').read_text())['records']
 additions={'papers.csv':[],'paper_taxonomy.csv':[]}
 for p in ITEMS:
  key=normalized_title_year_key(p)
  for name,rows in [*before.items(),('public_preview_papers.json',public)]:
   if any((p['doi'] and r.get('doi','').casefold()==p['doi'].casefold()) or normalized_title_year_key(r)==key for r in rows):raise ValueError(f'existing identity in {name}: {p["title"]}')
  id=pid(p);paper=dict.fromkeys(PAPERS_COLUMNS,'')
  for k in ('title','year','authors','venue','venue_id','venue_acronym','venue_type','venue_track','doi','paper_url','publication_type','abstract','tasks','image_scopes','research_types'):paper[k]=p[k]
  paper.update(paper_id=id,venue_name=p['venue'],raw_venue=p['venue'],scope_status='in_scope',source_database='manual',metadata_source='Primary-source literature review: '+json.dumps({'sources':p['sources'],'publication_status':p['publication_status'],'publication_details':p['details']},separators=(',',':')),curation_status='confirmed',review_status='reviewed',created_at=STAMP,updated_at=STAMP)
  additions['papers.csv'].append(paper)
  tax=dict.fromkeys(PAPER_TAXONOMY_COLUMNS,'');tax.update(taxonomy_id='paper_id:'+id,paper_id=id,title=p['title'],year=p['year'],doi=p['doi'],tasks=p['tasks'],image_scopes=p['image_scopes'],research_types=p['research_types'],taxonomy_status='reviewed',audited_at='2026-12-19')
  for dim,excerpt in [('tasks','Binary real-versus-AI-generated image detection is the evaluated forensic task.'),('image_scopes','Experiments concern fully generated synthetic images.'),('research_types','A new detector or training-time regularization method is the principal contribution.')]:
   tax[dim+'_status']='reviewed';tax[dim+'_evidence_tier']='primary_full_text';tax[dim+'_evidence_source']=p['sources'][0];tax[dim+'_evidence_excerpt']=excerpt
  additions['paper_taxonomy.csv'].append(tax)
 print({p['key']:pid(p) for p in ITEMS})
 if not args.apply:return
 additions['venue_aliases.csv']=[dict(alias=ITEMS[0]['venue'],venue_id='venue:iconip',venue_name=ITEMS[0]['venue'],venue_acronym='ICONIP',venue_type='conference',venue_track='main',review_status='confirmed',notes='Springer ICONIP 2026 proceedings https://link.springer.com/book/10.1007/978-981-92-8233-3')]
 for name,rows in additions.items():
  cols={'papers.csv':PAPERS_COLUMNS,'paper_taxonomy.csv':PAPER_TAXONOMY_COLUMNS,'venue_aliases.csv':VENUE_ALIAS_COLUMNS}[name]
  stream=io.StringIO(newline='');csv.DictWriter(stream,fieldnames=cols,lineterminator='\n',extrasaction='raise').writerows(rows)
  with (CURATED/name).open('ab') as f:f.write(stream.getvalue().encode())
 fact={'identity':{'paper_id':pid(ITEMS[1])},'fields':{'publication_status':'accepted','year':2026},'sources':ITEMS[1]['sources'],'known_dois':[''],'acceptance_source':'https://neurips.cc/Downloads/2026'}
 path=CURATED/'publication_details.json';data=json.loads(path.read_text());data.append(fact);path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
