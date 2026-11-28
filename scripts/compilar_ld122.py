import re,html,sys
src,out=sys.argv[1],sys.argv[2]
L=[l.strip() for l in open(src,encoding='utf-8').read().split('\n')]
L=L[2:L.index('Publicação:')]
LEIS={'5.045':'sapl10709','5.634':'sapl11518','6.225':'sapl12405','6.521':'sapl12766','6.780':'sapl13077','6.863':'sapl13195','7.012':'sapl13364','7.056':'sapl13421','7.178':'sapl13558','7.404':'sapl13863','7.405':'sapl13864','7.406':'sapl13865','7.444':'sapl13901'}
NOTA=re.compile(r'(alterad[oa]|acrescid[oa]|revogad[oa]).*?Lei nº ([\d.]+)/(\d{4})',re.I)
def nota(s):
    m=NOTA.search(s);k=m.group(1).lower()[:4];n,a=m.group(2),m.group(3)
    rot={'alte':'Redação dada','acre':'Incluído','revo':'Revogado'}[k]
    return {'tipo':k,'txt':f'({rot} pela Lei nº {n}, de {a})','n':n}
itens=[];i=0
while i<len(L):
    l=L[i]
    if l=='Nota Remissiva':
        it=itens[-1];it['nota']=nota(L[i+1]);i+=2
        ant=[]
        if i<len(L) and L[i].startswith('Altera'):
            i+=1
            while i+1<len(L) and NOTA.search(L[i]) and ' do art' in L[i]:
                ant.append((nota(L[i]),L[i+1]));i+=2
        orig=None
        if i<len(L) and L[i]=='Redação Original': orig=L[i+1];i+=2
        it['ant']=ant[::-1];it['orig']=orig;continue
    if l: itens.append({'t':l})
    i+=1
def achar(p):
    return next(k for k,x in enumerate(itens) if x['t'].startswith(p))
# correções de dados do RHNET (conferidas com o texto original do Legisla)
for p,o in [('b) (Revogado).','b) Unidade Gestora de Projetos Especiais;'),('c) (Revogado).','c) Companhia de Saneamento do Amazonas - COSAMA')]:
    k=next(k for k,x in enumerate(itens) if x['t']==p and x.get('orig','').startswith('VII'));itens[k]['orig']=o
itens[achar('VIII')]['t']='VIII - Secretaria de Estado das Cidades e Territórios:'
# alterações não registradas no RHNET (extraídas das leis no DOE)
k=achar('q) Secretaria de Estado do Desporto')
itens.insert(k+1,{'t':'r) Secretaria de Estado dos Direitos da Pessoa com Deficiência - SEPcD;','nota':{'tipo':'acre','txt':'(Incluído pela Lei nº 7.404, de 2025)','n':'7.404'}})
k=achar('II - a Polícia Civil');x=itens[k]
x.update(orig=x['t'],ant=[],t='II - a Polícia Civil, a Polícia Militar, o Corpo de Bombeiros Militar e a Defesa Civil do Amazonas, subordinados diretamente ao Governador do Estado e integrando, para efeitos operacionais, o Sistema Estadual de Segurança Pública;',nota={'tipo':'alte','txt':'(Redação dada pela Lei nº 7.056, de 2024)','n':'7.056'})
k=achar('e) Companhia de Gás do Estado do Amazonas');x=itens[k]
x.update(orig=x['t'],ant=[],t='e) (Revogada);',nota={'tipo':'revo','txt':'(Revogado pela Lei nº 6.521, de 2023)','n':'6.521'})
k=achar('a) Departamento Estadual de Trânsito - DETRAN')
itens[k+1:k+1]=[{'t':'XV - Secretaria de Estado de Energia, Mineração e Gás - SEMIG:','nota':{'tipo':'acre','txt':'(Incluído pela Lei nº 6.521, de 2023)','n':'6.521'}},
 {'t':'a) Companhia de Gás do Estado do Amazonas - CIGÁS.','nota':{'tipo':'acre','txt':'(Incluído pela Lei nº 6.521, de 2023)','n':'6.521'}}]
k=achar('II - o Reitor da Universidade do Estado do Amazonas, o Reitor');x=itens[k]
x['ant'].insert(1,({'tipo':'alte','txt':'(Redação dada pela Lei nº 6.780, de 2024)','n':'6.780'},'II - o Reitor da Universidade do Estado do Amazonas, o Reitor da Fundação Universidade Aberta da Terceira Idade, o Coordenador-Geral da Unidade de Gerenciamento do Programa de Aceleração do Desenvolvimento da Educação do Amazonas, o Coordenador Executivo da Unidade Gestora de Projetos Especiais, o Delegado-Geral de Polícia e os Comandantes da Polícia Militar do Estado e do Corpo de Bombeiros Militar;'))
# erro de cadastro no RHNET: alínea "d" do art. 5º, VII, apontando a SECT (que segue ativa) como incluída e revogada
itens=[x for x in itens if not (x['t']=='d) (Revogado).' and any(t2.startswith('d) Secretaria de Estado das Cidades') for _,t2 in x.get('ant',[])))]
# ---------- HTML ----------
e=html.escape
def lk(no):
    return f'<a class="nt" href="#{LEIS[no["n"]]}">{no["txt"]}</a>'
def cls(t):
    if t.startswith('LEI DELEGADA Nº'): return 'tit'
    if t.startswith('DISPÕE'): return 'ementa'
    if re.match(r'^Art\. ?\d',t): return 'art'
    if re.match(r'^CAP[IÍ]TULO',t) or t.replace('º','').isupper() and len(t)<260 and not t.startswith('LEI DELEGADA:'): return 'tit'
    return 'p'
def ancora(t):
    m=re.match(r'^Art\. ?(\d+)',t);return f' id="art{m.group(1)}"' if m else ''
def mesmo(a,b): return re.sub(r'\W','',a).lower()==re.sub(r'\W','',b).lower()
H=[]
for x in itens:
    t=x['t'];c=cls(t);no=x.get('nota')
    if not no: H.append(f'<p class="{c}"{ancora(t)}>{e(t)}</p>');continue
    if x.get('orig') and not (no['tipo']=='alte' and not x['ant'] and mesmo(x['orig'],t)):
        H.append(f'<p class="{c} old"><strike>{e(x["orig"])}</strike></p>')
    if no['tipo']=='revo' and not x.get('orig') and x.get('ant'):
        n2,t2=x['ant'][-1];H.append(f'<p class="{c}"><strike>{e(t2)}</strike> {lk(n2)} {lk(no)}</p>');continue
    for n2,t2 in x.get('ant',[]):
        H.append(f'<p class="{c} old"><strike>{e(t2)}</strike> {lk(n2)}</p>')
    if no['tipo']=='revo':
        base=x.get('orig') or t
        if H and H[-1].startswith(f'<p class="{c} old"><strike>{e(base)}</strike></p>'): H.pop()
        H.append(f'<p class="{c}"{ancora(base)}><strike>{e(base)}</strike> {lk(no)}</p>')
    else:
        H.append(f'<p class="{c}"{ancora(t)}>{e(t)} {lk(no)}</p>')
css='''<style>.comp p{margin:.35em 0;text-align:justify}.comp .tit{text-align:center;font-weight:700;margin-top:1em}.comp .ementa{margin-left:50%;font-size:.95em}.comp .art{margin-top:.8em}.comp strike{color:#7a7a7a}.comp .old{color:#7a7a7a}.comp a.nt{font-size:.9em;color:#0b5394;white-space:nowrap}.comp .cab{background:#f3f6fa;border-left:4px solid #0b5394;padding:.6em .9em;font-size:.9em}</style>'''
cab='<p class="cab"><b>Texto compilado</b> — redações anteriores aparecem <strike>riscadas</strike>, seguidas da lei que as alterou. Fontes: texto original (Legisla/DOE de 15/10/2019), notas remissivas do RHNET/SEAD e leis alteradoras publicadas no DOE. Este texto não substitui o publicado no Diário Oficial.</p>'
fim='<p class="p">GABINETE DO GOVERNADOR DO ESTADO DO AMAZONAS, em Manaus, 15 de outubro de 2019.</p>'
i=[k for k,h in enumerate(H) if 'GABINETE DO GOVERNADOR' in h]
open(out,'w',encoding='utf-8').write(css+'<div class="comp">'+cab+'\n'+'\n'.join(H)+'</div>\n')
print(len(H),'linhas')
