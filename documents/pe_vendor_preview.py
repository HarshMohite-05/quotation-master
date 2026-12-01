"""Unchanged vendor-page rendering and generic source-block position mapping."""
from __future__ import annotations
import io
import re
from collections import Counter
from pathlib import Path
from PIL import Image
import pdfplumber
import pypdfium2 as pdfium
from documents.pdf_export import convert_docx_to_pdf_libreoffice


def pdf_page_images(pdf_bytes, scale=1.6):
    pages=[]
    with pdfium.PdfDocument(pdf_bytes) as document:
        for index in range(len(document)):
            page=document[index];bitmap=page.render(scale=scale)
            buffer=io.BytesIO();bitmap.to_pil().save(buffer,format='PNG')
            pages.append({'page':index+1,'width':page.get_width(),'height':page.get_height(),'bytes':buffer.getvalue()})
            bitmap.close();page.close()
    return pages


def render_vendor_pages(source_path, output_dir):
    source=Path(source_path);folder=Path(output_dir);folder.mkdir(parents=True,exist_ok=True)
    if source.suffix.lower()=='.docx':
        pdf_path=convert_docx_to_pdf_libreoffice(str(source.resolve()),str(folder.resolve()))
        if not pdf_path:
            return {'pages':[],'pdf_bytes':None,'warnings':['Word page rendering is unavailable. Complete source blocks remain available for inspection; retry when PDF conversion is available.']}
        data=Path(pdf_path).read_bytes()
    elif source.suffix.lower()=='.pdf':data=source.read_bytes()
    else:
        with Image.open(source) as image:
            image=image.convert('RGB');buffer=io.BytesIO();image.save(buffer,format='PNG')
            return {'pages':[{'page':1,'width':image.width,'height':image.height,'bytes':buffer.getvalue()}], 'pdf_bytes':None,'warnings':[]}
    return {'pages':pdf_page_images(data),'pdf_bytes':data,'warnings':[]}


def _tokens(text):
    return [re.sub(r'([a-z])\1+',r'\1',token) for token in re.findall(r'\w+',str(text).casefold().translate(str.maketrans('²³','23')))]


def map_docx_regions(blocks,pdf_bytes):
    """Anchor source blocks to rendered text. Unmatched blocks stay in the complete inspector."""
    global_words=[];tables=[];images=[];dimensions=[]
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as document:
        for number,page in enumerate(document.pages,1):
            dimensions.append({'page':number,'width':page.width,'height':page.height})
            for word in page.extract_words():
                for token in _tokens(word['text']):global_words.append({'token':token,'page':number,'bbox':[word['x0'],word['top'],word['x1'],word['bottom']]})
            for table in page.find_tables():
                text='\n'.join('\t'.join(c or '' for c in row) for row in table.extract())
                tables.append({'page':number,'bbox':list(table.bbox),'tokens':Counter(_tokens(text))})
            for image in page.images:
                images.append({'page':number,'bbox':[image['x0'],image['top'],image['x1'],image['bottom']]})
    words=[w['token'] for w in global_words];starts={}
    for index,token in enumerate(words):starts.setdefault(token,[]).append(index)
    cursor=0
    for block in blocks:
        block['regions']=[]
        if block['kind'] in {'table','image','spacer'}:continue
        tokens=_tokens(block.get('text',''))
        if not tokens:continue
        match=None
        minimum=cursor if block.get('region')=='body' else 0
        # Use interior anchors as well as the beginning: PDF ligatures/subscripts can
        # alter extracted word boundaries without changing the rendered source page.
        candidates=[]
        length=min(5,len(tokens))
        for offset in range(min(max(1,len(tokens)-length+1),48)):
            anchor=tokens[offset:offset+length]
            if not anchor:continue
            for index in starts.get(anchor[0],[]):
                start=index-offset
                if start<minimum or start<0:continue
                if words[index:index+length]==anchor:
                    candidate=Counter(words[start:start+len(tokens)+3]);source=Counter(tokens)
                    score=sum(min(v,candidate[k]) for k,v in source.items())/max(1,len(tokens))
                    candidates.append((score,start))
        if candidates:
            score,match=max(candidates,key=lambda item:(item[0],-item[1]))
            if score<.55:match=None
        if match is None:continue
        end=match;source_index=0
        # Follow wraps and minor punctuation changes; don't consume the next section on mismatch.
        while source_index<len(tokens) and end<len(words):
            if words[end]==tokens[source_index]:end+=1;source_index+=1
            elif end+1<len(words) and words[end+1]==tokens[source_index]:end+=1
            else:break
        if source_index<len(tokens):
            end=min(len(words),match+len(tokens))
        grouped={}
        for word in global_words[match:max(match+1,end)]:
            bbox=word['bbox'];page=word['page']
            if page not in grouped:grouped[page]=bbox[:]
            else:
                old=grouped[page];grouped[page]=[min(old[0],bbox[0]),min(old[1],bbox[1]),max(old[2],bbox[2]),max(old[3],bbox[3])]
        block['regions']=[{'page':p,'bbox':b} for p,b in grouped.items()]
        block['position_verified']=source_index==len(tokens)
        if block.get('region')=='body':cursor=end
    # Ruled tables may span pages. Match every rendered fragment to its full source table.
    source_tables=[b for b in blocks if b['kind']=='table']
    frequencies=Counter(token for b in source_tables for token in set(_tokens(b.get('text',''))))
    for visual in tables:
        best=None;best_score=0
        for block in source_tables:
            counter=Counter(_tokens(block.get('text','')))
            shared=sum(min(count,counter[token])/(frequencies[token] or 1) for token,count in visual['tokens'].items())
            total=sum(count/(frequencies[token] or 1) for token,count in visual['tokens'].items())
            score=shared/max(total,1)
            if score>best_score:best,best_score=block,score
        if best is not None and best_score>.5:
            best['regions'].append({'page':visual['page'],'bbox':visual['bbox']})
            best['position_verified']=False  # advisory geometric match, source structure is authoritative
    used=set()
    for block in [b for b in blocks if b['kind']=='image']:
        candidates=[]
        for index,image in enumerate(images):
            if index in used:continue
            height=dimensions[image['page']-1]['height'];bbox=image['bbox']
            if block.get('region')=='header' and bbox[1]>height*.3:continue
            if block.get('region')=='footer' and bbox[3]<height*.7:continue
            candidates.append((index,image))
        if candidates:
            index,image=candidates[0];used.add(index)
            block['regions']=[{'page':image['page'],'bbox':image['bbox']}]
            block['position_verified']=False
    unmapped=sum(not b['regions'] for b in blocks if b['kind']!='spacer')
    return {'unmapped_blocks':unmapped,'pages':dimensions}
