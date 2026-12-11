"""Generate vector, searchable PDFs with true internal and external links."""
from io import BytesIO
from html import escape
import re
from urllib.parse import urlsplit
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.pdfbase.pdfmetrics import stringWidth

NAVY='#17334D'; TEAL='#286C72'; INK='#263746'; GREY='#637180'; LINE='#DCE3E7'; PALE='#F3F6F7'; GOLD='#B58A49'
S={}
for name,size,lead,font,col in [('body',9.2,12,'Helvetica',INK),('small',8.2,10,'Helvetica',INK),('label',8,10,'Helvetica-Bold',GREY),('heading',21,25,'Helvetica-Bold',NAVY),('sub',12,16,'Helvetica-Bold',NAVY),('hero',29,33,'Times-Bold',NAVY),('white',8,11,'Helvetica-Bold','#FFFFFF'),('muted',8.5,12,'Helvetica',GREY)]:
 S[name]=ParagraphStyle(name,keepWithNext=name in ('heading','sub'),fontName=font,fontSize=size,leading=lead,textColor=colors.HexColor(col),spaceAfter=0,allowWidows=0,allowOrphans=0,splitLongWords=True)
def clean(x):
 s=escape(str(x or '')).replace('\n','<br/>')
 s=re.sub(r'&lt;(br\s*/?|/p|/div)&gt;', '<br/>', s, flags=re.I)
 s=re.sub(r'&lt;(p|div)&gt;', '', s, flags=re.I)
 s=re.sub(r'&lt;li&gt;', '&#8226; ', s, flags=re.I)
 s=re.sub(r'&lt;/li&gt;', '<br/>', s, flags=re.I)
 s=re.sub(r'&lt;/?(ul|ol)&gt;', '', s, flags=re.I)
 s=re.sub(r'&lt;span\s+style=&quot;font-weight:\s*(?:bold|700);?&quot;&gt;', '<b>', s, flags=re.I)
 s=re.sub(r'&lt;span\s+style=&quot;font-style:\s*italic;?&quot;&gt;', '<i>', s, flags=re.I)
 s=re.sub(r'&lt;span\s+style=&quot;text-decoration:\s*underline;?&quot;&gt;', '<u>', s, flags=re.I)
 s=re.sub(r'&lt;span\s+style=&quot;color:\s*(#[0-9a-fA-F]{6});?&quot;&gt;', r'<font color="\1">', s, flags=re.I)
 s=re.sub(r'&lt;/span&gt;', '</font>', s, flags=re.I)
 s=re.sub(r'<(b|i|u)>(.*?)</font>', r'<\1>\2</\1>', s, flags=re.I)
 s=re.sub(r'&lt;(b|strong|i|em|u|font(?:\s+color=&quot;#[0-9a-fA-F]{6}&quot;)?)&gt;', r'<\1>', s, flags=re.I)
 s=re.sub(r'&lt;/(b|strong|i|em|u|font)&gt;', r'</\1>', s, flags=re.I)
 return s
def P(x='',style='body',raw=False):return Paragraph(str(x) if raw else clean(x),S[style])
def url(u):
 try:return u if urlsplit(u).scheme in ('http','https') and urlsplit(u).hostname else ''
 except ValueError:return ''
def link(label,u):return f'<link href="{escape(u,quote=True)}" color="{TEAL}"><u>{clean(label)}</u></link>' if u else clean(label)
def anchor(id):return f'<a name="{id}"/>'
def internal(label,id):return link(label,'#'+id)
def table(headers,rows,widths):
 data=[[P(x,'white') for x in headers]]+[[x if isinstance(x,Paragraph) else P(x,'small') for x in r] for r in rows]
 t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT',splitByRow=1,splitInRow=1)
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor(NAVY)),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),3.5),('BOTTOMPADDING',(0,0),(-1,-1),3.5),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor(PALE)]),('LINEBELOW',(0,1),(-1,-1),.35,colors.HexColor(LINE))]));return t

def build_pdf(d,summary=False,private=False):
 b=BytesIO(); p=d['profile']; academy=p.get('academy') or 'Academy';name=p.get('name') or 'Student'; story=[]; W=516
 def add(x):story.append(x)
 def space(n=9):add(Spacer(1,n))
 def heading(title,id=None):
  add(P((anchor(id) if id else '')+clean(title),'heading',True));space(5)
 def sub(title):
  space(9);add(P(title,'sub')); sp=Spacer(1,5);sp.keepWithNext=True;add(sp)
 def para(v,style='body'):add(P(v,style));space(6)
 def back():add(P(internal('Return to academic record','home'),'muted',True));space(8)
 def evidence(items):
  if not items:return
  sub('Supporting documentation')
  add(table(['Document','Description','Access'],[[x['title'],x['description'],P(link('Open document',url(x['url'])) if url(x['url']) else 'Not supplied','small',True)] for x in items],[178,250,88]))
 def kv(rows):add(table(['Field','Recorded information'],rows,[145,371]))
 def page(title,id):add(PageBreak());heading(title,id);back()
 def footer(c,doc):
  c.setStrokeColor(colors.HexColor(LINE));c.line(48,43,564,43);c.setFont('Helvetica',8);c.setFillColor(colors.HexColor(GREY));c.drawString(48,30,academy[:70]+'  |  Academic record');c.drawRightString(564,30,f'Page {doc.page}');
  c.setFillColor(colors.HexColor(NAVY));c.rect(48,756,516,3,fill=1,stroke=0);c.setFont('Helvetica-Bold',8);c.drawString(48,766,academy.upper()[:75]);c.setFont('Helvetica',8);c.drawRightString(564,766,'HOME EDUCATION  /  STUDENT RECORD')
 doc=SimpleDocTemplate(b,pagesize=letter,rightMargin=48,leftMargin=48,topMargin=54,bottomMargin=58,title=f'{name} | Academic Transcript',author=academy)
 add(P(anchor('home')+'ACADEMIC RECORD - '+clean(name),'heading',True));space(8);para(f'{academy}  |  {p.get("period", "")}', 'sub')
 rows=[]
 if private:rows += [[k,p[v]] for k,v in [('Date of birth','dob'),('Home address','address')] if p.get(v)]
 if rows:kv(rows)
 if private and d['guardians']:
  sub('Parent / guardian contacts');add(table(['Name / relation','Email','Telephone'],[[g['name']+' / '+g['relation'],g['email'],g['phone']] for g in d['guardians']],[180,200,136]))
 if not summary:
  sub('Record navigation');add(P('  •  '.join([internal('Standardized testing','tests'),internal('Awards and activities','awards'),internal('Certification','certification')]),'body',True))
 if p.get('grading_policy'):sub('Grading policy');para(p['grading_policy'])
 courses=d['courses']; groups={}
 credit_requests=[c for c in courses if c['hs_request']]
 detailed=lambda c: bool(c['overview'] or c['assessments'] or c['evidence'] or c['credit_basis'] or c['placement'] or c['materials'] or c['hours'])
 for c in courses:groups.setdefault((c['grade_level'],c['year'],c['school']),[]).append(c)
 grade_groups={}
 for c in courses:
  if c['grade_level'] in ('6','7','8'):
   grade_groups.setdefault(c['grade_level'],[]).append(c)
 if all(g in grade_groups for g in ('6','7','8')) and all(len(items)<=12 for items in grade_groups.values()):
  sub('Academic coursework')
  grouped=[(g,grade_groups[g]) for g in ('6','7','8')]; data=[]
  headers=[]
  for g,items in grouped:
   years=sorted({c['year'] for c in items if c['year']})
   schools=sorted({c['school'] for c in items if c['school']})
   context='; '.join(years)
   if schools:context += ('<br/>' if context else '')+'<br/>'.join(clean(school) for school in schools)
   headers.extend([P(f'Grade {g}<br/>{clean(context)}','white',True),'',''])
  data.append(headers); data.append([P(k,'label') for k in ['Course','CR','GR']*3])
  for i in range(max(len(items) for _,items in grouped)):
   r=[]
   for _,items in grouped:
    if i>=len(items):r.extend(['','','']);continue
    c=items[i];r.extend([P(internal(c['title'],'course-'+c['id']) if not summary and (detailed(c) or c['hs_request']) else clean(c['title']),'small',True),P(c['credit'] or '—','small'),P(c['grade'] or ('IP' if c['status']=='In progress' else '—'),'small')])
   data.append(r)
  totals=[]
  for _,items in grouped:
   total=sum(float(c['credit']) for c in items if c['credit'] and c['status']=='Completed');totals.extend([P('Completed credits','label'),P(f'{total:g}','small'),''])
  data.append(totals)
  t=Table(data,colWidths=[116,28,28]*3,repeatRows=2,hAlign='LEFT')
  t.setStyle(TableStyle([('SPAN',(i,0),(i+2,0)) for i in (0,3,6)]+[('BACKGROUND',(0,0),(-1,0),colors.HexColor(NAVY)),('BACKGROUND',(0,1),(-1,1),colors.HexColor('#E4EBEE')),('ROWBACKGROUNDS',(0,2),(-1,-2),[colors.white,colors.HexColor(PALE)]),('BACKGROUND',(0,-1),(-1,-1),colors.HexColor('#E4EBEE')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),4),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEAFTER',(2,0),(2,-1),1,colors.HexColor(LINE)),('LINEAFTER',(5,0),(5,-1),1,colors.HexColor(LINE))]));add(t);space(5);para('CR = recorded course credit; GR = final grade; IP = in progress; dash = not reported. Recorded credits are not district-awarded credits.','muted')
 else:
  for (g,y,school),items in groups.items():
   sub('Grade '+g+'  |  '+y+'  |  '+school)
   add(table(['Course','Credit','Grade','Status'],[[P(internal(c['title'],'course-'+c['id']) if not summary and detailed(c) else clean(c['title']),'small',True),c['credit'] or '—',c['grade'] or '—',c['status']] for c in items],[280,60,60,116]))
   total=sum(float(c['credit']) for c in items if c['credit'] and c['status']=='Completed');space(3);para(f'Recorded completed credits: {total:g} (not a district award).','muted')
 if credit_requests:
  sub('High-school credit information')
  add(table(['Course','Year','Grade','Credit','Basis for request'],[[P(internal(c['title'],'course-'+c['id']) if not summary else clean(c['title']),'small',True),c['year'],c['grade'] or '—',c['requested_credit'] or '—',P(c['credit_basis'] or '—','small',True)] for c in credit_requests],[90,60,30,30,306]))
  space(5)
 if not summary:evidence(d['evidence'])
 req=credit_requests
 if not summary:
  add(PageBreak())
  for index,c in enumerate(courses):
   if index:add(PageBreak())
   heading(c['title'],'course-'+c['id']);back()
   if c['overview'] or c['hours']:
    sub('Course overview')
    if c['overview']:para(c['overview'])
    if c['hours']:add(P('<b>Credit basis:</b> '+clean(c['hours']),'body',True));space(6)
   if c['materials']:sub('Course materials');para(c['materials'])
   if c['assessments']:
    sub('Assessment information');add(table(['Assessment','Details / performance','Weight','Grade'],[[x['name'],x['details'],x['weight'],x['grade']] for x in c['assessments']],[132,280,52,52]))
   evidence(c['evidence'])
  page('Standardized testing','tests')
 else:sub('Standardized testing')
 if d['tests']:
  for t in d['tests']:
   sub(t['category']);para('  |  '.join(filter(None,[t['title'],t['date'],t['grade_level'],t['year']])),'muted');para(t['result']);para('Proctored: '+(t['proctored'] or 'Not recorded'),'small')
   if url(t['url']):add(P(link('View assessment evidence',url(t['url'])),'small',True))
 if not summary:
  page('Awards and activities','awards')
  if d['awards']:add(table(['Activity / category','Date','Recognition / notes','Evidence'],[[P(clean(a['title'])+'<br/>'+clean(a['category']),'small',True),a['date'],P(clean(a['result'])+'<br/>'+clean(a['notes']),'small',True),P('<br/>'.join([link('Document',url(a['url'])) if url(a['url']) else '—']+([link('Article',url(a['additional_url']))] if url(a['additional_url']) else [])),'small',True)] for a in d['awards']],[160,78,205,73]))
  page('Parent certification','certification')
 else:sub('Parent certification')
 para(p.get('certification',''))
 for g in d['guardians']:
  space(20);para('Signature: ___________________________________     Date: __________________');para(g['name']+'  |  '+g['relation'],'muted')
  if private:para(g['email']+'  |  '+g['phone'],'muted')
 doc.build(story,onFirstPage=footer,onLaterPages=footer);return b.getvalue()
