"""Reversible, explicit cleanup of picked content; never change numeric quantities."""
import re
from copy import deepcopy
from difflib import SequenceMatcher


def cleanup(document, vendor='', replacement='NWTS'):
    changes=[]
    def transform(text):
        original=text
        if vendor.strip():text=re.sub(re.escape(vendor.strip()),lambda m:replacement,text,flags=re.I)
        text=re.sub(r'\bm3\b','m³',text)
        text=re.sub(r'\bPabbles\b','Pebbles',text,flags=re.I)
        text=re.sub(r'\bSend(?=\s+(?:Media|Filter|Sand))','Sand',text,flags=re.I)
        if text!=original:changes.append({'before':original,'after':text})
        return text
    def paragraph(paragraph):
        old=paragraph.get('text','');new=transform(old)
        runs=paragraph.get('runs',[])
        if new!=old and runs:
            styles=[]
            for run in runs:
                style={k:v for k,v in run.items() if k!='text'}
                styles.extend([style]*len(run.get('text','')))
            updated=[]
            for tag,a,b,c,d in SequenceMatcher(None,old,new,autojunk=False).get_opcodes():
                for offset,char in enumerate(new[c:d]):
                    origin=a+offset if tag=='equal' else a
                    style=styles[min(origin,len(styles)-1)] if styles else {}
                    if updated and {k:v for k,v in updated[-1].items() if k!='text'}==style:updated[-1]['text']+=char
                    else:updated.append(dict(deepcopy(style),text=char))
            paragraph['runs']=updated
        paragraph['text']=new
    for block in document.get('picked_blocks',[]):
        if block['kind']=='table':
            for row in block['rows']:
                for cell in row['cells']:
                    if cell.get('vmerge')=='continue':continue
                    cell['text']=transform(cell['text'])
                    for p in cell.get('paragraphs',[]):paragraph(p)
            block['text']='\n'.join('\t'.join(c['text'] for c in row['cells'] if c.get('vmerge')!='continue') for row in block['rows'])
        else:
            paragraph(block)
    unique=[]
    for item in changes:
        if item not in unique:unique.append(item)
    history=document.setdefault('cleanup_changes',[])
    for change in unique:
        if change not in history:history.append(change)
    return unique


def suspicious_ranges(document):
    result=[]
    for block in document.get('picked_blocks',[]):
        for match in re.finditer(r'(\d+(?:\.\d+)?)\s*(?:to|–|-)\s*(\d+(?:\.\d+)?)',block.get('text',''),re.I):
            if float(match[1])>float(match[2]):result.append({'block_id':block['id'],'range':match[0]})
    return result


def vendor_abbreviation(document):
    """Infer only a repeated, corroborated letter prefix; generic quotation labels are ignored."""
    text='\n'.join(b.get('text','') for b in document.get('blocks',[]))
    matches=re.findall(r'\b(?:quotation|offer|proposal)\s*(?:no\.?|number)\s*[:.-]?\s*([A-Z]{2,8})\s*[/_-]',text,re.I)
    for candidate in matches:
        if candidate.upper() in {'QTN','QUO','QUOTE','QUOT','REF','NWTS'}:continue
        repeated=len(re.findall(r'\b'+re.escape(candidate)+r'\b',text,re.I))>=3
        corroborated=bool(re.search(r'\b'+re.escape(candidate)+r'\b',document.get('source_file',''),re.I)) or any(re.match(r'^\s*(?:sub|subject)\s*:',b.get('text',''),re.I) and re.search(r'\b'+re.escape(candidate)+r'\b',b.get('text',''),re.I) for b in document.get('blocks',[]))
        if repeated and corroborated:return candidate
    return ''
