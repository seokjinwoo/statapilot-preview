"""Local notebook export. Input is plain text, cell matrices and embedded PNGs only."""
import base64, io, math, re, sys, textwrap
from pathlib import Path

MIME = {'docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'hwpx':'application/hwp+zip'}

def blocks(items):
    from PIL import Image
    def clean(v):
        return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', str(v))
    total=0
    for kind,value in items:
        if kind=='image':
            data=base64.b64decode(value,validate=True)
            with Image.open(io.BytesIO(data),formats=['PNG']) as im:
                w,h=im.size
                if w*h>25000000: raise ValueError('그림 크기 제한 초과')
                im.verify()
            yield kind,(data,w,h)
        elif kind=='table':
            cols=len(value[0])
            total+=cols*len(value)
            if total>30000 or not 1<=cols<=100 or any(len(r)!=cols for r in value):
                raise ValueError('표 크기나 열 수를 확인하세요.')
            yield kind,[[clean(x) for x in row] for row in value]
        else:
            yield kind,clean(value)

def word(items):
    from docx import Document
    from docx.shared import Pt, Mm, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d=Document()
    s=d.sections[0]
    s.page_width,s.page_height=Mm(210),Mm(297)
    s.left_margin=s.right_margin=s.top_margin=s.bottom_margin=Mm(18)
    def write(p,v,size=10,bold=False,color='233750',mono=False):
        run=p.add_run(v)
        run.font.name='Consolas' if mono else 'Calibri'
        run._element.rPr.rFonts.set(qn('w:eastAsia'),'맑은 고딕')
        run.font.size=Pt(size)
        run.bold=bold
        run.font.color.rgb=RGBColor.from_string(color)
    for k,v in items:
        if k=='image':
            data,w,h=v
            d.add_picture(io.BytesIO(data),width=Mm(min(170,220*w/h)))
        elif k=='table':
            t=d.add_table(rows=len(v),cols=len(v[0]))
            t.style='Table Grid'
            t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
            for i,row in enumerate(t.rows):
                for j,cell in enumerate(row.cells):
                    p=cell.paragraphs[0]
                    p.paragraph_format.space_after=Pt(3)
                    p.paragraph_format.space_before=Pt(3)
                    p.alignment=2 if i and j else 0
                    bg=OxmlElement('w:shd')
                    bg.set(qn('w:fill'),'214778' if not i else 'F1F6FA' if i%2 else 'FFFFFF')
                    cell._tc.get_or_add_tcPr().append(bg)
                    write(p,v[i][j],8 if len(v[i])>=6 else 9,not i,'FFFFFF' if not i else '21374C')
            d.add_paragraph().paragraph_format.space_after=Pt(0)
        else:
            title=k in ('h1','h2','h3')
            p=d.add_heading(level=int(k[1])) if title else d.add_paragraph()
            write(p,v,{'h1':19,'h2':15,'h3':12,'code':9}.get(k,10),title,
                  '164773' if title else '295CA0' if k=='code' else '233750',k=='code')
    out=io.BytesIO()
    d.save(out)
    return out.getvalue()

def hangul(items):
    lib=str(Path(__file__).parent/'lib')
    if lib not in sys.path: sys.path.append(lib)
    from hwpx import HwpxDocument
    d=HwpxDocument.new()
    for k,v in items:
        if k=='image':
            data,w,h=v
            width=min(145,195*w/h)
            d.add_picture(data,'png',width_mm=width,height_mm=width*h/w)
        elif k=='table':
            n=len(v[0])
            for offset in range(1,max(2,len(v)),20):
                rows=[v[0]]+v[offset:offset+20]
                t=d.add_table(len(rows),n,width=41800,height=2150*len(rows),header_rows=1,page_split='CELL',treat_as_char=False)
                for i,row in enumerate(rows):
                    for j,x in enumerate(row):
                        t.set_cell_text(i,j,x or ' ')
                        if not i:t.set_cell_shading(i,j,'#DFECFA')
                        run=t.cell(i,j).paragraphs[0].runs[0]
                        run.set_format(size=8 if n>=6 else 9,bold=not i)
                d.add_paragraph(' ')
        else:
            for line in v.splitlines():
                p=d.add_paragraph(line or ' ')
                if k in ('h1','h2','h3','code'):
                    p.runs[0].set_format(size={'h1':18,'h2':14,'h3':12,'code':9}[k],
                                         bold=k!='code',color='#194B80')
    return d.to_bytes()

def excel(items):
    import xlsxwriter
    out=io.BytesIO()
    book=xlsxwriter.Workbook(out,{'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False})
    ws=book.add_worksheet('Notebook')
    ws.hide_gridlines(2)
    ws.set_landscape()
    ws.fit_to_pages(1,0)
    items=list(items)
    width=max([7]+[len(v[0]) for k,v in items if k=='table'])
    ws.set_column(0,0,24)
    ws.set_column(1,width-1,17)
    def style(**kw):
        return book.add_format(dict({'font_name':'맑은 고딕','font_size':10,'valign':'vcenter','font_color':'#203752'},**kw))
    head=style(bg_color='#234B7A',font_color='white',bold=True,text_wrap=True)
    cell=style(bottom=1,bottom_color='#DFE9F2',text_wrap=True)
    code=style(bg_color='#EFF5FF',font_color='#174580',text_wrap=True,font_name='Consolas')
    body=style(text_wrap=True)
    title=style(bold=True,font_size=14,font_color='#174580',text_wrap=True)
    r=0
    for k,v in items:
        if k=='table':
            for i,row in enumerate(v):
                ws.set_row(r,min(405,21*max(math.ceil(len(x)/9) for x in row)+4))
                for j,x in enumerate(row):
                    if len(x)>32767:raise ValueError('Excel 셀 길이 제한 초과')
                    if i and j and re.fullmatch(r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+|\d*\.\d+)(?:[Ee][+-]?\d+)?',x) and math.isfinite(float(x.replace(',',''))):
                        ws.write_number(r,j,float(x.replace(',','')),cell)
                    else:ws.write_string(r,j,x,head if not i else cell)
                r+=1
        elif k=='image':
            data,w,h=v
            scale=min(745/w,530/h)
            count=math.ceil(h*scale/20)+1
            for j in range(count):ws.set_row(r+j,15)
            ws.insert_image(r,0,'graph.png',{'image_data':io.BytesIO(data),'x_scale':scale,'y_scale':scale})
            r+=count
        else:
            for line in v.splitlines():
                for chunk in textwrap.wrap(line,500,replace_whitespace=False,drop_whitespace=False) or ['']:
                    ws.set_row(r,28*max(1,math.ceil(len(chunk)/(38 if k.startswith('h') else 54))))
                    ws.merge_range(r,0,r,width-1,chunk,title if k.startswith('h') else code if k=='code' else body)
                    r+=1
        r+=1
    book.close()
    return out.getvalue()

def export(req):
    fmt=req['format']
    if fmt in ('tex','tex-table'):
        from latex_export import export_tex
        return export_tex(blocks(req['items']),fmt=='tex-table')
    return {'docx':word,'hwpx':hangul,'xlsx':excel}[fmt](blocks(req['items'])),MIME[fmt]
