"""Generate clearly identified demonstration quotations without storing live records."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from models.quotation import Quotation
from models.revision import QuotationRevision
from documents.context import DocumentContext
from documents.builder import generate_docx_bytes
p=argparse.ArgumentParser()
p.add_argument('output_directory',type=Path)
a=p.parse_args();a.output_directory.mkdir(parents=True,exist_ok=True)
for city in ['mumbai','ahmedabad']:
    snapshot={'quotation_number':'NWTS/26_27/005','date':'2026-04-08',
        'plant_system_name':'110 KLD MBR STP — DEMONSTRATION','quoted_amount':'1250000.75',
        'customer':{'company_name':'DEMONSTRATION CUSTOMER (fictional)','address':'Demo Address (not a delivery address)',
            'city':city.title(),'pincode':'000000','site_location':'Demonstration Project','contact_person':'Demo Contact'},
        'terms':[{'id':'taxes','title':'Taxes','text':'18% GST Extra'},
                 {'id':'payment','title':'Payment Terms','text':'100% advance.'},
                 {'id':'delivery','title':'Delivery','text':'12–14 days from receipt of Purchase Order and advance.'},
                 {'id':'custom_demo','title':'Demonstration','text':'Sample only. Not a valid commercial offer.'}],
        'signatory':{'name':'DEMONSTRATION SIGNATORY (fictional)','email':'demo@example.test'}}
    q=Quotation(id=0,quotation_number=snapshot['quotation_number'],quotation_format='commercial',city=city)
    rev=QuotationRevision(id=0,quotation_id=0,revision_number=0,snapshot_data=json.dumps(snapshot))
    ctx=DocumentContext.from_quotation_and_revision(q,rev,[])
    destination=a.output_directory/f'Commercial-Demonstration-{city}.docx'
    destination.write_bytes(generate_docx_bytes(ctx))
    print(destination)
