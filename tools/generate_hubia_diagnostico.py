from __future__ import annotations

import io
import os
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image, ImageEnhance, ImageOps
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

OUT = Path("dist/Hubia_Diagnostico_Transformacao_Operacional.pdf")
ASSETS = Path("dist/assets")
OUT.parent.mkdir(parents=True, exist_ok=True)
ASSETS.mkdir(parents=True, exist_ok=True)

W, H = landscape(A4)

NAVY = HexColor("#06152B")
NAVY_2 = HexColor("#0A2140")
BLUE = HexColor("#118BFF")
BLUE_2 = HexColor("#37A8FF")
GOLD = HexColor("#F2B94B")
GREEN = HexColor("#38D996")
WHITE = HexColor("#FFFFFF")
INK = HexColor("#0B1F35")
MUTED = HexColor("#5F6F82")
PALE = HexColor("#EFF6FC")
LINE = HexColor("#C9D9E8")

FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_COND = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf"
FONT_COND_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"

pdfmetrics.registerFont(TTFont("DV", FONT_REG))
pdfmetrics.registerFont(TTFont("DV-B", FONT_BOLD))
pdfmetrics.registerFont(TTFont("DVC", FONT_COND))
pdfmetrics.registerFont(TTFont("DVC-B", FONT_COND_BOLD))


def download(url: str, dest: Path) -> Path | None:
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "Hubia-PDF/1.0"})
        r.raise_for_status()
        dest.write_bytes(r.content)
        return dest
    except Exception as exc:
        print(f"Warning: could not download {url}: {exc}")
        return None


def prepare_image(source: Path, dest: Path, size: tuple[int, int], brightness: float = 1.0) -> Path:
    im = Image.open(source).convert("RGB")
    im = ImageOps.fit(im, size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    if brightness != 1.0:
        im = ImageEnhance.Brightness(im).enhance(brightness)
    im.save(dest, quality=92)
    return dest


def rr(c: canvas.Canvas, x: float, y: float, w: float, h: float, radius: float, fill, stroke=None, sw=1):
    c.setLineWidth(sw)
    if fill is not None:
        c.setFillColor(fill)
    if stroke is not None:
        c.setStrokeColor(stroke)
    c.roundRect(x, y, w, h, radius, fill=1 if fill is not None else 0, stroke=1 if stroke is not None else 0)


def txt(c, text, x, y, size=12, color=INK, font="DV", anchor="left"):
    c.setFont(font, size)
    c.setFillColor(color)
    if anchor == "center":
        c.drawCentredString(x, y, text)
    elif anchor == "right":
        c.drawRightString(x, y, text)
    else:
        c.drawString(x, y, text)


def para(c, html, x, y_top, w, h, size=11, leading=None, color=INK, font="DV", align=TA_LEFT):
    style = ParagraphStyle(
        "p",
        fontName=font,
        fontSize=size,
        leading=leading or size * 1.35,
        textColor=color,
        alignment=align,
        spaceAfter=0,
    )
    p = Paragraph(html, style)
    aw, ah = p.wrap(w, h)
    p.drawOn(c, x, y_top - ah)
    return ah


def line_icon(c, kind: str, cx: float, cy: float, s: float, color=BLUE_2):
    c.saveState()
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(max(1.3, s * 0.06))
    if kind == "excel":
        c.rect(cx-s*.42, cy-s*.34, s*.84, s*.68, fill=0, stroke=1)
        c.line(cx-s*.15, cy-s*.34, cx-s*.15, cy+s*.34)
        c.line(cx-s*.42, cy+s*.08, cx+s*.42, cy+s*.08)
    elif kind == "manual":
        c.circle(cx, cy+s*.2, s*.14, fill=0, stroke=1)
        c.line(cx, cy+s*.05, cx, cy-s*.25)
        c.line(cx-s*.22, cy-s*.03, cx+s*.22, cy-s*.03)
    elif kind == "scatter":
        for dx, dy in [(-.28,.22),(.22,.26),(-.22,-.22),(.28,-.18)]:
            c.circle(cx+dx*s, cy+dy*s, s*.09, fill=0, stroke=1)
        c.line(cx-s*.19,cy+s*.15,cx+s*.13,cy+s*.2)
        c.line(cx-s*.16,cy-s*.16,cx+s*.2,cy-s*.12)
    elif kind == "errors":
        c.circle(cx,cy,s*.36,fill=0,stroke=1)
        c.line(cx-s*.22,cy-s*.22,cx+s*.22,cy+s*.22)
        c.line(cx-s*.22,cy+s*.22,cx+s*.22,cy-s*.22)
    elif kind == "visibility":
        c.bezier(cx-s*.42,cy,cx-s*.18,cy+s*.3,cx+s*.18,cy+s*.3,cx+s*.42,cy)
        c.bezier(cx-s*.42,cy,cx-s*.18,cy-s*.3,cx+s*.18,cy-s*.3,cx+s*.42,cy)
        c.circle(cx,cy,s*.12,fill=1,stroke=0)
    elif kind == "isolated":
        c.rect(cx-s*.4,cy-s*.28,s*.28,s*.56,fill=0,stroke=1)
        c.rect(cx+s*.12,cy-s*.28,s*.28,s*.56,fill=0,stroke=1)
        c.setDash(3,3); c.line(cx-s*.12,cy,cx+s*.12,cy); c.setDash()
    elif kind == "diagnostic":
        c.circle(cx-s*.08,cy+s*.05,s*.25,fill=0,stroke=1)
        c.line(cx+s*.1,cy-s*.14,cx+s*.35,cy-s*.39)
    elif kind == "plan":
        c.rect(cx-s*.35,cy-s*.35,s*.7,s*.7,fill=0,stroke=1)
        for i in range(3):
            yy=cy+s*.22-i*s*.22
            c.circle(cx-s*.2,yy,s*.035,fill=1,stroke=0)
            c.line(cx-s*.1,yy,cx+s*.22,yy)
    elif kind == "build":
        c.circle(cx-s*.18,cy+s*.15,s*.17,fill=0,stroke=1)
        c.circle(cx+s*.2,cy-s*.15,s*.17,fill=0,stroke=1)
        c.line(cx-s*.05,cy+s*.02,cx+s*.07,cy-s*.04)
    elif kind == "launch":
        c.line(cx,cy-s*.35,cx,cy+s*.28)
        c.line(cx,cy+s*.28,cx-s*.18,cy+s*.08)
        c.line(cx,cy+s*.28,cx+s*.18,cy+s*.08)
        c.line(cx-s*.3,cy-s*.35,cx+s*.3,cy-s*.35)
    elif kind == "support":
        c.circle(cx,cy,s*.34,fill=0,stroke=1)
        c.arc(cx-s*.22,cy-s*.07,cx+s*.22,cy+s*.37,0,180)
        c.line(cx-s*.34,cy,cx-s*.34,cy-s*.18)
        c.line(cx+s*.34,cy,cx+s*.34,cy-s*.18)
    c.restoreState()


def draw_header(c, dark=True, section=""):
    if logo_file and logo_file.exists():
        try:
            c.drawImage(ImageReader(str(logo_file)), 34, H-62, width=110, height=38, preserveAspectRatio=True, mask='auto', anchor='sw')
        except Exception:
            txt(c,"HUBIA",34,H-48,22,WHITE if dark else INK,"DVC-B")
    else:
        txt(c,"HUBIA",34,H-48,22,WHITE if dark else INK,"DVC-B")
    if section:
        txt(c, section.upper(), W-34, H-43, 8.5, GREEN if dark else BLUE, "DV-B", "right")


def footer(c, dark=True, page=1):
    col = Color(1,1,1,alpha=.65) if dark else MUTED
    c.setStrokeColor(Color(1,1,1,alpha=.15) if dark else LINE)
    c.line(34, 24, W-34, 24)
    txt(c, "hubia.pt", 34, 10, 8.5, col, "DV")
    txt(c, f"Diagnóstico e Transformação Operacional  ·  {page}/4", W-34, 10, 8.5, col, "DV", "right")


def page1(c):
    c.setFillColor(NAVY); c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor(NAVY_2); c.circle(W+40,H-40,250,fill=1,stroke=0)
    c.setFillColor(Color(BLUE.red,BLUE.green,BLUE.blue,alpha=.10)); c.circle(W-80,H-110,190,fill=1,stroke=0)
    draw_header(c, True, "Transformação operacional")

    txt(c,"MENOS DESPERDÍCIO.",44,H-126,30,WHITE,"DVC-B")
    txt(c,"MAIS CONTROLO.",44,H-165,30,WHITE,"DVC-B")
    txt(c,"MAIS CRESCIMENTO.",44,H-204,30,GOLD,"DVC-B")
    c.setStrokeColor(GOLD); c.setLineWidth(3); c.line(44,H-224,112,H-224)
    para(c,"Sistemas, CRM, automações e integrações adaptados aos processos reais da sua empresa.",44,H-252,360,90,15,20,WHITE,"DV-B")
    para(c,"A Hubia identifica bloqueios operacionais, centraliza informação e transforma rotinas manuais em fluxos digitais mais simples, mensuráveis e escaláveis.",44,H-326,350,95,10.5,15,Color(1,1,1,alpha=.78),"DV")

    # Evidence chips
    chips=[("+700 h","libertadas por ano"),("95%","menos erros e retrabalho"),("13.933 €","benefício anual medido")]
    x=44
    for val,lab in chips:
        rr(c,x,92,112,58,10,Color(1,1,1,alpha=.06),Color(1,1,1,alpha=.13))
        txt(c,val,x+12,126,17,GREEN,"DV-B")
        para(c,lab,x+12,116,90,24,7.8,9.2,Color(1,1,1,alpha=.70),"DV")
        x+=122

    # Right visual
    vx,vy,vw,vh=438,106,350,348
    rr(c,vx-6,vy-6,vw+12,vh+12,20,Color(1,1,1,alpha=.055),Color(1,1,1,alpha=.16))
    if habilfix_file and habilfix_file.exists():
        c.saveState()
        p=c.beginPath(); p.roundRect(vx,vy,vw,vh,16); c.clipPath(p,stroke=0,fill=0)
        c.drawImage(ImageReader(str(habilfix_file)),vx,vy,width=vw,height=vh,preserveAspectRatio=False,mask='auto')
        c.setFillColor(Color(NAVY.red,NAVY.green,NAVY.blue,alpha=.32)); c.rect(vx,vy,vw,vh,fill=1,stroke=0)
        c.restoreState()
    rr(c,vx+20,vy+22,vw-40,78,12,Color(NAVY.red,NAVY.green,NAVY.blue,alpha=.90),Color(1,1,1,alpha=.18))
    txt(c,"REUNIÃO PRESENCIAL SEM CUSTO",vx+38,vy+72,12,GOLD,"DV-B")
    para(c,"30 minutos para perceber onde a sua empresa pode ganhar tempo, controlo e capacidade de crescimento.",vx+38,vy+56,vw-76,42,9.5,13,WHITE,"DV")
    footer(c,True,1)
    c.showPage()


def page2(c):
    c.setFillColor(PALE); c.rect(0,0,W,H,fill=1,stroke=0)
    draw_header(c,False,"Diagnóstico operacional")
    txt(c,"QUANDO A OPERAÇÃO DEPENDE",34,H-100,25,INK,"DVC-B")
    txt(c,"DE CONTROLO MANUAL, O CRESCIMENTO TRAVA.",34,H-132,25,BLUE,"DVC-B")
    para(c,"Os sinais aparecem no dia a dia: tarefas repetidas, decisões sem dados atualizados e informação que demora a chegar às pessoas certas.",34,H-154,720,50,11,15,MUTED,"DV")

    cards=[
        ("manual","PROCESSOS MANUAIS","Tarefas repetitivas que consomem tempo da equipa."),
        ("scatter","INFORMAÇÃO ESPALHADA","Dados, ficheiros e documentos distribuídos por várias ferramentas."),
        ("excel","DEPENDÊNCIA DE EXCEL","Controlo operacional vulnerável a versões, erros e trabalho duplicado."),
        ("errors","RETRABALHO E ERROS","Falhas pequenas acumulam custos e reduzem a consistência dos processos."),
        ("visibility","FALTA DE VISIBILIDADE","A gestão não consegue perceber rapidamente o estado real da operação."),
        ("isolated","SISTEMAS ISOLADOS","Ferramentas que não comunicam obrigam a copiar e validar informação."),
    ]
    card_w,card_h=240,112
    start_x,start_y=34,H-294
    for i,(icon,title,body) in enumerate(cards):
        col=i%3; row=i//3
        x=start_x+col*(card_w+25); y=start_y-row*(card_h+18)
        rr(c,x,y,card_w,card_h,14,WHITE,LINE)
        rr(c,x+14,y+50,48,48,12,HexColor("#E9F4FF"),None)
        line_icon(c,icon,x+38,y+74,31,BLUE)
        txt(c,title,x+76,y+83,10,INK,"DV-B")
        para(c,body,x+76,y+66,145,50,8.7,11.5,MUTED,"DV")

    rr(c,34,48,W-68,52,12,NAVY,None)
    txt(c,"O diagnóstico não começa pela tecnologia.",52,78,12,GOLD,"DV-B")
    txt(c,"Começa por perceber onde existe perda de tempo, risco, falta de controlo e oportunidade de escala.",52,60,10,WHITE,"DV")
    footer(c,False,2)
    c.showPage()


def page3(c):
    c.setFillColor(WHITE); c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor(NAVY); c.rect(0,H-102,W,102,fill=1,stroke=0)
    draw_header(c,True,"Caso real · Habilfix")
    txt(c,"RESULTADOS MEDIDOS NUM PROJETO REAL",34,H-86,24,WHITE,"DVC-B")

    # Left case narrative and image
    x,y,w,h=34,78,380,375
    rr(c,x,y,w,h,18,PALE,None)
    txt(c,"ANTES",x+20,y+h-34,9,BLUE,"DV-B")
    para(c,"Processos críticos dependiam de validação manual, informação dispersa e controlo repetido.",x+20,y+h-49,w-40,55,11,15,INK,"DV-B")
    if habilfix_file and habilfix_file.exists():
        c.saveState(); p=c.beginPath(); p.roundRect(x+20,y+108,w-40,190,12); c.clipPath(p,stroke=0,fill=0)
        c.drawImage(ImageReader(str(habilfix_file)),x+20,y+108,width=w-40,height=190,preserveAspectRatio=False,mask='auto')
        c.restoreState()
    txt(c,"SOLUÇÃO HUBIA",x+20,y+82,9,BLUE,"DV-B")
    para(c,"Plataforma operacional à medida para ligar produção, documentos, cobranças e faturação, com acesso direto no terreno.",x+20,y+67,w-40,52,9.4,12.6,MUTED,"DV")

    metrics=[
        ("723,5 h","libertadas por ano","Tempo operacional recuperado."),
        ("95%","menos erros e retrabalho","Processos com maior consistência."),
        ("90%","menos perda de matéria-prima","Menos desperdício no fluxo produtivo."),
        ("13.933 €","benefício económico anual","Impacto estimado nos resultados."),
    ]
    mx,my=438,340
    mw,mh=170,116
    for i,(val,lab,note) in enumerate(metrics):
        col=i%2; row=i//2
        xx=mx+col*(mw+18); yy=my-row*(mh+18)
        rr(c,xx,yy,mw,mh,14,NAVY,None)
        txt(c,val,xx+18,yy+74,21,GREEN if i<3 else GOLD,"DV-B")
        para(c,lab,xx+18,yy+62,mw-36,36,9.2,11.4,WHITE,"DV-B")
        para(c,note,xx+18,yy+27,mw-36,20,7.5,9,Color(1,1,1,alpha=.62),"DV")

    rr(c,438,78,358,82,13,HexColor("#F5FAFE"),LINE)
    txt(c,"O QUE MUDOU",456,136,9,BLUE,"DV-B")
    para(c,"A tecnologia deixou de ser apenas uma ferramenta: passou a libertar tempo, reduzir perdas e dar mais controlo à gestão.",456,122,322,44,10,13,INK,"DV")
    para(c,"Resultados medidos no projeto Habilfix com base nos dados fornecidos pela operação. Não constituem garantia de resultados para outros projetos.",438,59,358,28,7.2,9,MUTED,"DV")
    footer(c,False,3)
    c.showPage()


def page4(c):
    c.setFillColor(NAVY); c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor(Color(BLUE.red,BLUE.green,BLUE.blue,alpha=.08)); c.circle(80,H-80,190,fill=1,stroke=0)
    draw_header(c,True,"Metodologia e contacto")
    txt(c,"DO DIAGNÓSTICO AO SUPORTE",34,H-105,28,WHITE,"DVC-B")
    para(c,"Um processo claro para transformar necessidades reais em soluções digitais funcionais, com validação próxima e evolução contínua.",34,H-129,710,55,11,15,Color(1,1,1,alpha=.72),"DV")

    steps=[
        ("01","DIAGNÓSTICO","Entendemos a empresa, os processos e os principais bloqueios.","diagnostic"),
        ("02","PLANEAMENTO","Definimos prioridades, funcionalidades, integrações e plano de trabalho.","plan"),
        ("03","DESENVOLVIMENTO","Construímos a solução com validações e acompanhamento próximo.","build"),
        ("04","IMPLEMENTAÇÃO","Ativamos o sistema, configuramos integrações e apoiamos a equipa.","launch"),
        ("05","SUPORTE CONTÍNUO","Acompanhamos, otimizamos e evoluímos a solução conforme a empresa cresce.","support"),
    ]
    sx=34; sy=252; sw=142; sh=174
    for i,(num,title,body,icon) in enumerate(steps):
        x=sx+i*(sw+15)
        rr(c,x,sy,sw,sh,15,Color(1,1,1,alpha=.055),Color(1,1,1,alpha=.13))
        rr(c,x+14,sy+108,45,45,12,Color(BLUE.red,BLUE.green,BLUE.blue,alpha=.18),None)
        line_icon(c,icon,x+36.5,sy+130.5,28,BLUE_2)
        txt(c,num,x+sw-15,sy+139,10,GREEN,"DV-B","right")
        txt(c,title,x+14,sy+88,8.5,GOLD,"DV-B")
        para(c,body,x+14,sy+75,sw-28,62,8.2,10.8,WHITE,"DV")

    # CTA and contact strip
    rr(c,34,64,764,154,18,WHITE,None)
    txt(c,"VAMOS CONVERSAR?",55,178,20,INK,"DVC-B")
    para(c,"Reunião presencial de 30 minutos, sem custo e sem compromisso, para analisar oportunidades de melhoria na sua operação.",55,159,355,54,10.5,14,MUTED,"DV")
    rr(c,55,91,250,38,9,BLUE,None)
    txt(c,"AGENDAR DIAGNÓSTICO",180,104,10,WHITE,"DV-B","center")
    c.linkURL("mailto:negocios@hubia.pt?subject=Diagn%C3%B3stico%20Operacional",(55,91,305,129),relative=0)

    c.setStrokeColor(LINE); c.line(435,86,435,194)
    txt(c,"AILSSON SANTOS",462,179,11,INK,"DV-B")
    txt(c,"Co-founder & CRO (Chief Revenue Officer)",462,161,8.8,MUTED,"DV")
    txt(c,"+351 913 455 396",462,133,9.5,INK,"DV-B")
    txt(c,"negocios@hubia.pt  ·  hubia.pt",462,114,9.2,BLUE,"DV-B")
    para(c,"Rua de Fernandes Tomás, 633 - 2DT Sala 03 - Porto",462,96,300,32,8.5,11,MUTED,"DV")
    c.linkURL("tel:+351913455396",(462,125,590,143),relative=0)
    c.linkURL("mailto:negocios@hubia.pt",(462,104,585,122),relative=0)
    c.linkURL("https://hubia.pt",(605,104,670,122),relative=0)
    c.linkURL("https://www.google.com/maps/search/?api=1&query=Rua+de+Fernandes+Tom%C3%A1s+633+Porto",(462,68,780,100),relative=0)
    footer(c,True,4)
    c.showPage()


# Assets: real Hubia logo and real Habilfix case visual from Hubia's public repositories.
logo_download = download("https://www.hubia.pt/images/logo/logo-hubia2.png", ASSETS / "logo.png")
if logo_download:
    logo_file = prepare_image(logo_download, ASSETS / "logo_prepared.png", (700, 240), 1.15)
else:
    logo_file = None

poster_url = "https://raw.githubusercontent.com/hubia-projects/hubia-websites/84aaeaf6f21c221d0bc0c6d80c97ff7153a17489/public/images/home-casos-reais/" + quote("Habilfix-ChatGPT Image 16_07_2026, 00_43_50 (2).png")
poster_download = download(poster_url, ASSETS / "habilfix.png")
if not poster_download:
    poster_download = download("https://img.youtube.com/vi/QlAa-AEmvlw/maxresdefault.jpg", ASSETS / "habilfix.jpg")
if poster_download:
    habilfix_file = prepare_image(poster_download, ASSETS / "habilfix_prepared.jpg", (1200, 760), 1.02)
else:
    habilfix_file = None

c = canvas.Canvas(str(OUT), pagesize=(W,H), pageCompression=1)
c.setTitle("Hubia — Diagnóstico e Transformação Operacional")
c.setAuthor("Hubia")
c.setSubject("Diagnóstico operacional, automação e transformação digital para empresas")
c.setCreator("Hubia")
page1(c)
page2(c)
page3(c)
page4(c)
c.save()
print(f"Created {OUT} ({OUT.stat().st_size} bytes)")
