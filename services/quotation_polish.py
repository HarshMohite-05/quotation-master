"""Conservative display conventions; technical values are never converted."""
import re


def normalise_text(text):
    protected=[]
    def hold(match):
        protected.append(match.group())
        return f'\ue000{len(protected)-1}\ue001'
    text=re.sub(r'https?://\S+|www\.\S+|\bNWTS/[^\s]+|\b(?:Model|Reference|Identifier|Part No\.)\s*:[^\n]+|(?:[A-Za-z]:[\\/]|(?<!\S)/)[\w./\\-]+|\b[\w.-]+/(?:[\w.-]+/)*[\w.-]+\.[A-Za-z]{2,5}\b|\b[\w.-]+@[\w.-]+',hold,str(text))
    text=re.sub(r'(?<![A-Za-z_])m(?:\^?3|³)\s*/\s*(h|hr|hour|day)\b',lambda m:'m³/'+('h' if m[1].casefold() in {'h','hr','hour'} else 'day'),text,flags=re.I)
    text=re.sub(r'(?<![A-Za-z_])(?:ltr|litres?|liters?)\b','L',text,flags=re.I)
    text=re.sub(r'\blph\b','L/h',text,flags=re.I)
    text=re.sub(r'\blot\b','Lot',text,flags=re.I)
    text=re.sub(r'\b(\d+)\s*W\s*\+\s*(\d+)\s*S\b',r'\1W + \2S',text,flags=re.I)
    # Protect recognised units before spacing alternative slashes.
    def hold_unit(match):
        unit=re.sub(r'\s+','',match.group())
        unit={'mg/l':'mg/L','l/h':'L/h','l/hr':'L/h'}.get(unit.casefold(),unit)
        protected.append(unit)
        return f'\ue000{len(protected)-1}\ue001'
    text=re.sub(r'(?<![A-Za-z_])(?:m[³²]?|L|mg|kg|g|mm|cm)\s*/\s*(?:h|hr|day|min|s|L|m[³²]?|cm[²³]?)\b',hold_unit,text,flags=re.I)
    text=re.sub(r'(?<=[A-Za-z])\s*/\s*(?=[A-Za-z])',' / ',text)
    for i,value in enumerate(protected):text=text.replace(f'\ue000{i}\ue001',value)
    text=re.sub(r'(\d)(?=(?:mm|cm|m³|m²|m|L|kg|kW|ppm)\b)',r'\1 ',text)
    return text


def preservation_error(original,corrected):
    before=normalise_text(original);after=normalise_text(corrected)
    numbers=lambda value:re.findall(r'\d+(?:\.\d+)?',value)
    if numbers(before)!=numbers(after):return 'changed numbers'
    units=lambda value:re.findall(r'(?<!\w)(?:m[³²](?:/\w+)?|mg/L|kg/h|L/h|ppm|KLD|kW|HP|mm|cm|L|kg)\b',value,re.I)
    if [u.casefold() for u in units(before)]!=[u.casefold() for u in units(after)]:return 'changed units'
    for term in ('minimum','approximately','approx','equivalent','compulsory','maximum','excluding','inclusive','extra','not','without'):
        if len(re.findall(r'\b'+term+r'\b',before,re.I))!=len(re.findall(r'\b'+term+r'\b',after,re.I)):
            return 'changed a technical or commercial qualification'
    # Brand, material and model fields are authoritative, even when misspelt.
    fields=lambda value:re.findall(r'\b(?:Make|Brand|MOC|Material|Model)\s*:\s*([^\n]+)',value,re.I)
    if [re.sub(r'\s+','',v).casefold() for v in fields(before)]!=[re.sub(r'\s+','',v).casefold() for v in fields(after)]:return 'changed a brand, material or model'
    if original.count('\n')!=corrected.count('\n'):return 'changed line breaks'
    return None
