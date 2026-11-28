import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import requests

st.set_page_config(page_title='WAR TRADING | WIN', layout='wide')
st.markdown('''<style>.stApp{background:#0b1220;color:#e5edf9} [data-testid="stMetric"]{background:#152238;padding:14px;border-radius:10px} h1,h2,h3{color:#83b5ff}</style>''',unsafe_allow_html=True)
st.title('WAR TRADING')
st.subheader('WIN — LIVE MARKET 1.0')
# Configure exact provider symbols in sidebar; no proxy is silently substituted.
assets=[('DI1FUT',20,True,''),('WDOFUT',18,True,''),('VXBR',15,True,''),('S&P 500 FUT',13,False,'ES=F'),('ITUB4',10,False,'ITUB4.SA'),('PETR4',9,False,'PETR4.SA'),('VALE3',8,False,'VALE3.SA'),('VIX',7,True,'^VIX')]
with st.sidebar:
    st.header('Fontes de dados')
    st.caption('Informe os símbolos exatos do Yahoo Finance, se disponíveis. Para DI, selecione um vencimento líquido e mantenha-o consistente.')
    symbols={a:st.text_input(a,s,key=a) for a,w,inv,s in assets}
    endpoint=st.text_input('URL HTTPS de feed próprio (opcional)', '')
    st.caption('Feed JSON por ativo: change_pct, timestamp ISO 8601 com fuso. Veja README.')
    max_age=st.number_input('Idade máxima da cotação (min)',1,1440,30)
    neutral=st.number_input('Faixa neutra (%)',0.0,1.0,0.0,0.01)

@st.cache_data(ttl=55,show_spinner=False)
def yahoo(symbol):
    if not symbol.strip(): return None
    try:
        t=yf.Ticker(symbol.strip())
        d=t.history(period='5d',interval='1d',auto_adjust=False)
        m=t.history(period='1d',interval='1m',auto_adjust=False)
        if len(d)<2 or m.empty: return None
        last=m.Close.dropna()
        if last.empty: return None
        stamp=last.index[-1]
        prior=d[d.index.date < stamp.date()].Close.dropna()
        if prior.empty or prior.iloc[-1]==0:return None
        return float((last.iloc[-1]/prior.iloc[-1]-1)*100),stamp,'Yahoo Finance'
    except Exception:return None

@st.cache_data(ttl=55,show_spinner=False)
def feed(url):
    if not url.startswith('https://'):return {}
    try:
        r=requests.get(url,timeout=8);r.raise_for_status(); data=r.json();return data if isinstance(data,dict) else {}
    except Exception:return {}

@st.fragment(run_every='60s')
def dashboard():
    now=pd.Timestamp.now(tz='America/Sao_Paulo')
    external=feed(endpoint)
    with ThreadPoolExecutor(max_workers=8) as pool:
        quotes=list(pool.map(yahoo,[symbols[a] for a,*_ in assets]))
    buy=sell=flat=coverage=0; rows=[]
    for (a,w,inv,_),q in zip(assets,quotes):
        if a in external:
            try:
                x=external[a];q=(float(x['change_pct']),pd.Timestamp(x['timestamp']),'Feed próprio')
            except Exception:pass
        status='INDISPONÍVEL'; pct=None; stamp='—'; source='—'
        if q:
            try:
                pct,ts,source=q;ts=pd.Timestamp(ts)
                if ts.tzinfo is None:raise ValueError('Fuso ausente')
                ts=ts.tz_convert('America/Sao_Paulo');stamp=ts.strftime('%d/%m %H:%M')
                age=(now-ts).total_seconds()/60
                if not (-1<=age<=max_age):status='DESATUALIZADO'
                elif not pd.notna(pct) or abs(pct)==float('inf'):status='INVÁLIDO'
                else:
                    coverage+=w
                    direction=0 if abs(pct)<=neutral else (1 if pct>0 else -1)*(-1 if inv else 1)
                    if direction>0:buy+=w;status='COMPRA'
                    elif direction<0:sell+=w;status='VENDA'
                    else:flat+=w;status='LATERAL'
            except Exception:status='INVÁLIDO'
        rows.append({'Ativo':a,'Peso':f'{w}%','Variação':f'{pct:+.2f}%' if pct is not None else '—','Impacto':status,'Cotação BRT':stamp,'Fonte':source})
    st.caption(f'Consulta: {now:%d/%m/%Y %H:%M:%S} BRT | atualização a cada 60 s | cotações podem ter atraso')
    c=st.columns(4)
    for col,label,value in zip(c,['Compra','Venda','Neutro','Cobertura'],[buy,sell,flat,coverage]):col.metric(label,f'{value}%')
    score=buy-sell
    verdict='DADOS INSUFICIENTES' if coverage<75 else 'FORTE COMPRA' if buy>=75 else 'FORTE VENDA' if sell>=75 else 'COMPRA' if score>=25 else 'VENDA' if score<=-25 else 'LATERAL'
    fig=go.Figure(go.Indicator(mode='gauge+number',value=score if coverage>=75 else 0,title={'text':verdict},gauge={'axis':{'range':[-100,100]},'bar':{'color':'#e5edf9'},'steps':[{'range':[-100,-75],'color':'#a52c40'},{'range':[-75,-25],'color':'#d46b45'},{'range':[-25,25],'color':'#c6a43a'},{'range':[25,75],'color':'#478b64'},{'range':[75,100],'color':'#159b65'}]}))
    fig.update_layout(template='plotly_dark',paper_bgcolor='#0b1220',height=300,margin=dict(l=25,r=25,t=65,b=15));st.plotly_chart(fig,use_container_width=True)
    df=pd.DataFrame(rows)
    def color(v):return 'color: #42df9b' if v=='COMPRA' else 'color: #ff707b' if v=='VENDA' else 'color: #e7c45c'
    st.dataframe(df.style.map(color,subset=['Impacto']),hide_index=True,use_container_width=True)
    if coverage<75:st.warning('Cobertura abaixo de 75%. Nenhum viés operacional confirmado. Dados ausentes não são considerados neutros.')
    st.caption('Variação frente ao fechamento anterior. Pesos heurísticos, sem backtest. Confluência não é probabilidade de acerto. Fora do pregão, dados antigos são excluídos.')
dashboard()
