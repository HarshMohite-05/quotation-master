"""Commercial quotation validation and its single source of subject/price values."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import copy
from datetime import date


def quoted_amount(value):
    import re
    text = str(value).strip().removeprefix('₹').strip()
    if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d+)?', text):
        raise ValueError('Quoted Amount must be a valid, non-negative INR amount.')
    text = text.replace(',', '')
    try:
        amount = Decimal(text)
        if not amount.is_finite() or amount < 0: raise ValueError()
        return amount.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise ValueError('Quoted Amount must be a valid, non-negative INR amount.') from None


def normalize_commercial(snapshot, *, validate=False):
    result = copy.deepcopy(snapshot)
    if result.get('manual_commercial'):
        from documents.manual_commercial import validate as validate_manual
        payload = copy.deepcopy(result['manual_commercial'])
        payload['date'] = date.fromisoformat(payload['date'])
        payload.setdefault('format_version', 2)
        result['manual_commercial'].setdefault('format_version', 2)
        if validate:
            validate_manual(payload)
        result.update(plant_system_name=payload['plant'], subject='Quotation for '+payload['plant'],
                      date=payload['date'].isoformat(), quotation_number=payload['number'], quoted_amount='0',
                      customer={'company_name':payload['client'], 'address':payload['address'],
                                'site_location':payload['site'] if payload.get('include_site',True) else '', 'contact_person':payload['attention'] if payload.get('include_attention',True) else ''},
                      terms=payload['terms'], signatory={'name':payload.get('signatory_name',''),'email':payload.get('signatory_email','info@nirmaanwatertech.com')},
                      agreement_terms=[], custom_sections=[], pricing={'overall_discount':'0','additional_charges':'0'})
        result['pricing_items'] = [{'item_type':'pricing','sr_no':index,'item_name':row['description'],
                                   'rate':'0','amount':'0','quantity':'1','tax_percent':'0'}
                                  for index,row in enumerate(payload['rows'],1)]
        return result
    name = str(result.get('plant_system_name') or result.get('subject', '')).strip()
    if name.startswith('Quotation for '): name = name[len('Quotation for '):]
    raw_amount = result.get('quoted_amount')
    if raw_amount is None:
        previous = result.get('pricing_items', [])
        raw_amount = previous[0].get('rate', '0') if len(previous) == 1 else '0'
    amount = quoted_amount(raw_amount)
    result['plant_system_name'] = name
    result['subject'] = f'Quotation for {name}'
    result['quoted_amount'] = str(amount)
    result['pricing_items'] = [{'item_type': 'pricing', 'sr_no': 1, 'item_name': name,
        'description': '', 'quantity': '1', 'unit': 'Lot', 'rate': str(amount),
        'amount': str(amount), 'tax_percent': '0', 'discount_percent': '0'}]
    result['pricing'] = {'overall_discount': '0', 'additional_charges': '0'}
    result['agreement_terms'] = []
    result['custom_sections'] = []
    if validate:
        customer = result.get('customer', {})
        for key, label in [('company_name','Client company name'),('address','Client address'),
                           ('site_location','Site/project name'),('contact_person','Attention person')]:
            if not str(customer.get(key) or '').strip(): raise ValueError(f'{label} is required.')
        if not name: raise ValueError('Plant / System Name is required.')
        try: date.fromisoformat(result['date'])
        except (KeyError, ValueError, TypeError): raise ValueError('Quotation date is required.') from None
        seen = set()
        for term in result.get('terms', []):
            if not str(term.get('title') or '').strip() or not str(term.get('text') or '').strip():
                raise ValueError('Every included term needs a name and details, including Extended Warranty.')
            identity = term.get('id')
            if identity in {'payment','delivery'}:
                if identity in seen: raise ValueError(f'Select only one {identity} alternative.')
                seen.add(identity)
        signatory = result.get('signatory', {})
        if not str(signatory.get('name') or '').strip() or not str(signatory.get('email') or '').strip():
            raise ValueError('Select an authorized signatory with a configured email ID.')
    return result


def customer_address(customer):
    address=str(customer.get('address') or '').strip()
    missing=[str(customer.get(key) or '').strip() for key in ['city','pincode']
             if customer.get(key) and str(customer[key]).casefold() not in address.casefold()]
    return address + ('\n'+' '.join(missing) if missing else '')
