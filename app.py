import streamlit as st
import yfinance as yf
import pandas as pd
import requests, math, html
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title='WAR TRADING | WIN',layout='wide')
TZ='America/Sao_Paulo'
ASSETS=[('DI1FUT',20,True,''),('WDOFUT',18,True,''),('VXBR',15,True,''),('S&P 500 FUT',13,False,'ES=F'),('ITUB4',10,False,'ITUB4.SA'),('PETR4',9,False,'PETR4.SA'),('VALE3',8,False,'VALE3.SA'),('VIX',7,True,'^VIX')]
st.markdown('''<style>.stApp{background:#0b1220;color:#e8efff} .stApp h1,.stApp h2,.stApp h3{color:#e8efff} .stApp [data-testid="stCaptionContainer"]{color:#aabbd0} .wtgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.wtcard{background:#152238;border:1px solid #263b56;border-radius:12px;padding:12px;color:#e8efff}.wtcard b{font-size:28px;display:block}.wtrow{background:#152238;border-radius:8px;padding:11px;margin:6px 0;color:#e8efff;display:grid;grid-template-columns:1fr 1fr;gap:5px}.wtmuted{color:#aabbd0;font-size:12px}.wtbrand{color:#79b2ff;font-weight:800;font-size:28px;letter-spacing:2px}</style><div class="wtbrand">WAR TRADING</div>''',unsafe_allow_html=True)
st.subheader('WIN — LIVE MARKET 1.2')
with st.sidebar:
    symbols={a:st.text_input(a,s,key=a) for a,w,inv,s in ASSETS}
    max_age=st.number_input('Idade máxima (min)',1,120,30)
    neutral=st.number_input('Faixa neutra (%)',0.0,1.0,0.0,0.01)
    st.caption('DI deve ser cotado em taxa, não em preço unitário. Feed opcional via secrets: QUOTE_FEED_URL e QUOTE_FEED_TOKEN.')
@st.cache_data(ttl=55,show_spinner=False)
def yahoo(symbol):
    if not symbol.strip(): return None
    try:
        t=yf.Ticker(symbol.strip()); d=t.history(period='10d',interval='1d',auto_adjust=False); m=t.history(period='5d',interval='1m',auto_adjust=False)
        last=m.Close.dropna(); stamp=last.index[-1]; prior=d[d.index.date<stamp.date()].Close.dropna()
        if prior.empty or prior.iloc[-1]==0:return None
        return float((last.iloc[-1]/prior.iloc[-1]-1)*100),stamp,'Yahoo Finance'
    except Exception:return None
PROXIES={'DI1FUT':('IRFM11.SA',False),'WDOFUT':('BRL=X',True),'VXBR':('EWZ',False)}
@st.cache_data(ttl=55,show_spinner=False)
def wdo():
    try:
        r=requests.get('https://mesadodolar.com.br/api/v1/futuro',params={'contrato':'WDO'},timeout=8);r.raise_for_status()
        data=r.json()['dados']; contracts=[x for x in data['vencimentos'] if x['simbolo'].startswith('WDO') and float(x.get('contratos_hoje') or 0)>0 and not x.get('ultimo_negocio_antigo',False)]
        x=max(contracts,key=lambda x:float(x['contratos_hoje']))
        return ((float(x['ultimo'])/float(x['ajuste_anterior'])-1)*100,pd.Timestamp(x['ultimo_negocio_em']),'Mesa do Dólar · '+x['simbolo']+' · vs ajuste · atraso 15 min')
    except Exception:return None

def valid(q,now):
    try:
        p,t,_=q;t=pd.Timestamp(t)
        return t.tzinfo is not None and math.isfinite(p) and (now-t).total_seconds()>=-60
    except Exception:return False

def choose(originals,proxy,inv,proxy_inv,now,max_age):
    originals=[q for q in originals if valid(q,now)]
    for q in originals:
        if (now-pd.Timestamp(q[1])).total_seconds()/60<=max_age:return q,inv,False
    if valid(proxy,now) and (now-pd.Timestamp(proxy[1])).total_seconds()/60<=max_age:return proxy,proxy_inv,True
    # Historical reference only; preserve original preference.
    if originals:return max(originals,key=lambda q:pd.Timestamp(q[1])),inv,False
    return (proxy,proxy_inv,True) if valid(proxy,now) else (None,inv,False)

@st.cache_data(ttl=55,show_spinner=False)
def feed(url,token):
    if not url.startswith('https://'):return {}
    try:
        r=requests.get(url,headers={'Authorization':'Bearer '+token} if token else {},timeout=8);r.raise_for_status(); x=r.json();return x if isinstance(x,dict) else {}
    except Exception:return {}
def secret(k):
    try:return str(st.secrets.get(k,''))
    except Exception:return ''
def direction(p,inv,n):return 0 if abs(p)<=n else (1 if p>0 else -1)*(-1 if inv else 1)
def verdict(b,s,c):return 'DADOS INSUFICIENTES' if c<75 else 'FORTE COMPRA' if b>=75 else 'FORTE VENDA' if s>=75 else 'COMPRA' if b-s>=25 else 'VENDA' if s-b>=25 else 'LATERAL'
def gauge(score,label):
    def pt(a,r):return (170+r*math.cos(a),145+r*math.sin(a))
    paths=''
    for lo,hi,c in [(-100,-75,'#d9414b'),(-75,-25,'#e78443'),(-25,25,'#dfbf47'),(25,75,'#76b977'),(75,100,'#24b87b')]:
        x,y=pt(math.pi+(lo+100)*math.pi/200,112);X,Y=pt(math.pi+(hi+100)*math.pi/200,112);paths+=f'<path d="M{x} {y} A112 112 0 0 1 {X} {Y}" stroke="{c}" stroke-width="20" fill="none"/>'
    needle='' if score is None else f'<g transform="rotate({score*.9} 170 145)"><path d="M165 145 L170 40 L175 145 Z" fill="#fff"/></g><circle cx="170" cy="145" r="7" fill="#fff"/>'
    return f'<div style="text-align:center;color:#e8efff;font-weight:bold">{label}<svg viewBox="0 0 340 180" style="width:100%;max-width:420px;display:block;margin:auto">{paths}{needle}<text x="45" y="173" fill="#ff707b" font-size="12">VENDA</text><text x="295" y="173" fill="#42df9b" font-size="12" text-anchor="end">COMPRA</text></svg></div>'
@st.fragment(run_every='60s')
def dashboard():
    external=feed(secret('QUOTE_FEED_URL'),secret('QUOTE_FEED_TOKEN'))
    with ThreadPoolExecutor(max_workers=12) as pool:
        wdo_future=pool.submit(wdo)
        jobs={s:pool.submit(yahoo,s) for s in set(symbols.values())|{x[0] for x in PROXIES.values()} if s}
        quotes={s:f.result() for s,f in jobs.items()}; wdo_quote=wdo_future.result()
    now=pd.Timestamp.now(tz=TZ); buy=sell=flat=coverage=0; rows=[]
    for a,w,inv,_ in ASSETS:
        originals=[]
        if a in external:
            try:
                x=external[a];originals.append((float(x['change_pct']),pd.Timestamp(x['timestamp']),'Feed autorizado'))
            except Exception:pass
        if a=='WDOFUT':originals.append(wdo_quote)
        originals.append(quotes.get(symbols[a]))
        ps,pi=PROXIES.get(a,('',inv))
        q,inv,is_proxy=choose(originals,quotes.get(ps),inv,pi,now,max_age)
        if q is not None and is_proxy:q=(q[0],q[1],q[2]+' · PROXY '+ps)
        pct=None;stamp='—';source='—';status='INDISPONÍVEL';impact='—'
        if q is not None:
            try:
                p,ts,source=q;ts=pd.Timestamp(ts)
                if ts.tzinfo is None or not math.isfinite(p):raise ValueError()
                ts=ts.tz_convert(TZ);age=(now-ts).total_seconds()/60
                if age< -1:raise ValueError()
                pct=p;stamp=ts.strftime('%d/%m/%Y %H:%M');d=direction(p,inv,neutral);impact={1:'COMPRA',-1:'VENDA',0:'LATERAL'}[d]
                if age>max_age:status='ÚLTIMA COTAÇÃO • SEM VALIDADE AO VIVO'
                else:
                    status='RECENTE';coverage+=w;buy+=w if d==1 else 0;sell+=w if d==-1 else 0;flat+=w if d==0 else 0
            except Exception:status='INVÁLIDO';pct=None;impact='—'
        rows.append((a,w,pct,stamp,source,status,impact))
    label=verdict(buy,sell,coverage)
    if coverage>=75:st.session_state['last_valid']=(now.strftime('%d/%m/%Y %H:%M:%S'),label,buy,sell,coverage)
    st.caption(f'Consulta: {now:%d/%m/%Y %H:%M:%S} BRT • 60 s • dados podem ter atraso')
    cards=''.join(f'<div class="wtcard">{k}<b style="color:{c}">{v}%</b></div>' for k,v,c in [('Compra',buy,'#42df9b'),('Venda',sell,'#ff707b'),('Neutro',flat,'#e7c45c'),('Cobertura',coverage,'#79b2ff')]);st.markdown('<div class="wtgrid">'+cards+'</div>',unsafe_allow_html=True)
    st.markdown(gauge(buy-sell if coverage>=75 else None,label),unsafe_allow_html=True)
    if coverage<75:
        st.warning('Sem sinal atual: cobertura inferior a 75%. Fora do pregão ou com atraso, a última cotação fica visível apenas para referência.')
        if 'last_valid' in st.session_state:
            t,l,b,s,c=st.session_state['last_valid'];st.info(f'Última leitura válida desta sessão: {t} BRT | {l} | Compra {b}% • Venda {s}% • Cobertura {c}%')
    for a,w,p,t,src,status,impact in rows:
        color={'COMPRA':'#42df9b','VENDA':'#ff707b','LATERAL':'#e7c45c'}.get(impact,'#aabbd0');v='—' if p is None else f'{p:+.2f}%';vc='#42df9b' if p and p>0 else '#ff707b' if p and p<0 else '#e8efff'
        st.markdown(f'<div class="wtrow"><b>{a} · {w}%</b><b style="text-align:right;color:{vc}">{v}</b><span class="wtmuted">{html.escape(t)} BRT · {html.escape(src)}</span><span style="text-align:right;color:{color}">{impact if status=="RECENTE" else "Histórico: "+impact if p is not None else "—"}</span><span class="wtmuted" style="grid-column:1/-1">{status}</span></div>',unsafe_allow_html=True)
    st.markdown('Fonte WDO: [Mesa do Dólar](https://mesadodolar.com.br). Proxies não equivalem aos originais; EWZ mede sentimento, não volatilidade. DI e VXBR originais exigem feed autorizado ou ticker confirmado.')
    st.caption('Pesos heurísticos. Variação frente ao fechamento anterior (WDO Mesa: ajuste anterior). Não é probabilidade de acerto. Atualização enquanto a sessão está ativa.')
dashboard()
