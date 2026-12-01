"""Plant report proofreading proposals; only explicit acceptance changes a draft."""
import copy,hashlib,json,re
from pathlib import Path
from services.quotation_polish import preservation_error
from difflib import SequenceMatcher
from ai.client import default_ai_client
from ai.pe_report_client import complete


def fields(snapshot):
    result=[]
    def add(path,label):
        value=get(snapshot,path)
        if isinstance(value,str) and value.strip() and re.search(r'[A-Za-z]',value):result.append({'id':str(len(result)),'path':path,'label':label,'text':value})
    for key,label in [('subject','Subject'),('pe_greeting','Greeting'),('introduction','Cover passage'),('project_notes','Project notes'),('optional_offer_text','Optional offers')]:
        if key in snapshot:add([key],label)
    def blocks(items,path):
        for i,block in enumerate(items):
            base=path+[i]
            if block.get('kind')=='table':
                for ri,row in enumerate(block.get('rows',[])):
                    for ci,cell in enumerate(row['cells']):
                        if cell.get('vmerge')=='continue':continue
                        cp=base+['rows',ri,'cells',ci]
                        add(cp+['text'],f'Table {i+1} · row {ri+1}, column {cell["column"]+1}')
                        if cell.get('tables'):blocks(cell['tables'],cp+['tables'])
            elif block.get('kind') in {'paragraph','heading','list'}:add(base+['text'],f'Technical block {i+1}')
    blocks(snapshot.get('pe_vendor_document',{}).get('picked_blocks',[]),['pe_vendor_document','picked_blocks'])
    for key,enabled in [('pricing_items',True),('commercial_terms',snapshot.get('add_commercial_terms',True)),('agreement_terms',snapshot.get('add_agreement_terms',True))]:
        if not enabled:continue
        for i,row in enumerate(snapshot.get(key,[])):
            if not row.get('selected',True):continue
            for attr in (['description','item_name'] if key=='pricing_items' else ['title','text']):
                if attr in row:add([key,i,attr],f'{key.replace("_"," ").title()} {i+1} · {attr}')
    return result


def get(snapshot,path):
    value=snapshot
    for part in path:value=value[part]
    return value


def fingerprint(snapshot):
    return hashlib.sha256(json.dumps(fields(snapshot),sort_keys=True).encode()).hexdigest()


def clarification_items(snapshot):
    """Report absent quantities/label values without filling in technical facts."""
    result=[]
    for entry in fields(snapshot):
        for label in re.findall(r'\b(Make|Type|Material|MOC|Flow|Head|Capacity|Size)\s*:\s*(?=\n|$)',entry['text']):
            result.append({'label':entry['label'],'issue':label+' has no value; please confirm.'})
    def tables(blocks):
        for block in blocks:
            if block.get('kind')!='table':continue
            rows=block.get('rows',[])
            quantity=None;header_index=None
            for ri,row in enumerate(rows[:3]):
                for cell in row.get('cells',[]):
                    if re.sub(r'\s+','',cell.get('text','')).casefold() in {'quantity','qty'}:
                        quantity=cell['column'];header_index=ri
            if quantity is not None:
                for ri,row in enumerate(rows[header_index+1:],header_index+2):
                    cells=[c for c in row.get('cells',[]) if c['column']==quantity and c.get('vmerge')!='continue']
                    if cells and not cells[0].get('text','').strip():
                        result.append({'label':f'Table row {ri}','issue':'Quantity is missing; the document displays —. Please confirm the actual quantity.'})
            for row in rows:
                for cell in row.get('cells',[]):tables(cell.get('tables',[]))
    tables(snapshot.get('pe_vendor_document',{}).get('picked_blocks',[]))
    for key in ('equipment','client_rows'):
        for i,item in enumerate(snapshot.get(key,[]),1):
            if item.get('quantity') is None or str(item.get('quantity','')).strip()=='':
                result.append({'label':f'{key.replace("_"," ").title()} item {i}','issue':'Quantity is missing; please confirm.'})
    return result


def review(snapshot):
    if not default_ai_client.is_available:return {'success':False,'message':'AI proofreading is unavailable. Your quotation is unchanged.'}
    entries=fields(snapshot);changes=[]
    prompt=(Path(__file__).resolve().parents[1]/'ai/prompts/final_quotation_review.txt').read_text()
    clarifications=[];summary=[]
    warnings=[];completed=0
    batches=[];batch=[];size=0
    for entry in entries:
        if batch and (len(batch)>=8 or size+len(entry['text'])>4500):batches.append(batch);batch=[];size=0
        batch.append(entry);size+=len(entry['text'])
    if batch:batches.append(batch)
    for batch in batches:
        lookup={e['id']:e for e in batch}
        try:
            ok,content,_=complete([{'role':'system','content':prompt},{'role':'user','content':json.dumps([{'id':e['id'],'text':e['text']} for e in batch])}])
            if not ok:
                warnings.append(content or 'AI request failed.')
                if '(429)' in content or 'Status 429' in content:
                    warnings.append('Remaining passages were not checked because the provider rate limit was reached.');break
                continue
            content=re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$', '',content)
            response=json.loads(content)
            proposed=response.get('changes')
            if not isinstance(proposed,list):raise ValueError('Invalid corrections')
            completed+=1;seen=set()
            for item in response.get('clarifications',[]) or []:
                if isinstance(item,dict) and str(item.get('id','')) in lookup and isinstance(item.get('issue'),str):
                    clarifications.append({'label':lookup[str(item['id'])]['label'],'issue':item['issue']})
            summary.extend(s for s in (response.get('summary',[]) or []) if isinstance(s,str))
            for change in proposed:
                if not isinstance(change,dict):warnings.append('Skipped an invalid AI suggestion.');continue
                cid=str(change.get('id',''));entry=lookup.get(cid);corrected=change.get('corrected')
                if not entry or cid in seen or not isinstance(corrected,str) or not corrected.strip():
                    warnings.append('Skipped an AI suggestion with an invalid field or text.');continue
                seen.add(cid);original=entry['text']
                if original==corrected:continue
                if error:=preservation_error(original,corrected):
                    warnings.append(entry['label']+': rejected a suggestion that '+error+'.');continue
                changes.append({**entry,'corrected':corrected})
        except (ValueError,TypeError,KeyError,AttributeError):
            warnings.append('The AI returned an unreadable review for part of the quotation. Check again to review that part.')
        except Exception:
            warnings.append('The AI request failed for part of the quotation. Try checking again.')
    warnings=list(dict.fromkeys(warnings))
    if not completed and batches:
        return {'success':False,'message':' '.join(warnings)+' Your quotation is unchanged.'}
    return {'success':True,'fingerprint':fingerprint(snapshot),'changes':changes,'warnings':warnings,
            'clarifications':clarifications,'summary':list(dict.fromkeys(summary))}


def replace_paragraph(p,old,new):
    runs=p.get('runs',[]);styles=[]
    for run in runs:styles.extend([{k:v for k,v in run.items() if k!='text'}]*len(run.get('text','')))
    updated=[]
    for tag,a,b,c,d in SequenceMatcher(None,old,new,autojunk=False).get_opcodes():
        for offset,char in enumerate(new[c:d]):
            origin=a+offset if tag=='equal' else a
            style=styles[min(origin,len(styles)-1)] if styles else {}
            if updated and {k:v for k,v in updated[-1].items() if k!='text'}==style:updated[-1]['text']+=char
            else:updated.append(dict(copy.deepcopy(style),text=char))
    p['text']=new;p['runs']=updated


def apply(snapshot,result,selected):
    if not result.get('success') or result.get('fingerprint')!=fingerprint(snapshot):raise ValueError('The quotation changed. Run the AI check again before accepting corrections.')
    allowed={c['id']:c for c in result['changes']}
    if not set(selected)<=set(allowed):raise ValueError('Invalid correction selection.')
    for cid in selected:
        change=allowed[cid];path=change['path'];parent=get(snapshot,path[:-1]);parent[path[-1]]=change['corrected']
        if path[-1]=='text' and 'pe_vendor_document' in path:
            if 'paragraphs' in parent:
                lines=change['corrected'].split('\n');offset=0
                for p in parent['paragraphs']:
                    old=p.get('text','');count=old.count('\n')+1
                    text='\n'.join(lines[offset:offset+count]);offset+=count
                    replace_paragraph(p,old,text)
            else:replace_paragraph(parent,change['text'],change['corrected'])
        if path==['subject']:snapshot['plant_name']=change['corrected']
        if path==['introduction']:snapshot['pe_passage_edited']=True
    def refresh(block):
        if block.get('kind')=='table':
            block['text']='\n'.join('\t'.join(c['text'] for c in row['cells'] if c.get('vmerge')!='continue') for row in block['rows'])
            for row in block['rows']:
                for cell in row['cells']:
                    for nested in cell.get('tables',[]):refresh(nested)
    for block in snapshot.get('pe_vendor_document',{}).get('picked_blocks',[]):refresh(block)
    return len(selected)
