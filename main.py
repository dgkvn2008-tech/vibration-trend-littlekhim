import json,math,os
from statistics import median as M
I=os.environ.get('MAKEFUN_INPUT_DIR','/input');O=os.environ.get('MAKEFUN_OUTPUT_DIR','/output')
def m(x):return M(x)if x else 0.
def C(t,v):
 a=[i for i in range(len(v))if v[i]>.3*m(v)];T=[t[i]for i in a]
 if len(a)<15 or T[-1]-T[0]<14:return'insufficient_data',None
 L=[math.log(v[i])for i in a];n=len(L);k=[]
 for i in range(n):
  N=[L[j]for j in range(max(0,i-3),min(n,i+4))if j-i]
  if len(N)>1:
   c=m(N);d=abs(L[i]-c)
   if d>max(.35,6*m([abs(x-c)for x in N])+.3)and abs((L[i-1]if i else c)-c)<d/2 and abs((L[i+1]if i+1<n else c)-c)<d/2:continue
  k.append(i)
 R=[T[i]for i in range(1,n)if T[i]-T[i-1]>=3];q=[i for i in k if not any(0<=T[i]-r<1.5 for r in R)]
 if len(q)>14:k=q
 ta=[T[i]for i in k];lv=[L[i]for i in k];n=len(ta)
 if n<15:return'insufficient_data',None
 s=[]
 for i in range(n):
  x=[j for j in range(n)if abs(ta[j]-ta[i])<=2.5]
  if len(x)<5:x=sorted(range(n),key=lambda j:abs(ta[j]-ta[i]))[:5]
  s.append(m([lv[j]for j in x]))
 def F(f):
  for k in range(6,n):
   u=f(s[:k])
   if s[k]<=u:continue
   p=max(range(k,n),key=lambda i:s[i])
   if min(s[k:p+1])>u and s[p]-m(s[:k])>.18:return k
 f=lambda p:max(p)+.05;j=F(f)
 if j is None:f=lambda p:sorted(p)[int(.9*(len(p)-1))]+.02;j=F(f)
 if j is None:return'no_change',None
 b=m(s[:j]);P=max(s[j:]);E=m(s[-max(4,n//8):]);up=E-b>=.45*(P-b);th=b+.5*(P-b)
 h=max(b+.5*(m(lv[j:j+7])-b),f(s[:j]));k=j
 while k>6 and ta[j]-ta[k-1]<=6 and m(lv[k-1:k+2])>h:k-=1
 j=k;o=(ta[j-1]+ta[j])/2
 po=[i for i in range(n)if ta[i]>=o];be=[i for i in range(n)if ta[i]<o];sp=ta[po[-1]]-ta[po[0]]if po else 0
 if up and 1<sum(lv[i]>th for i in po)<6 and len(po)<7 and T[-1]-((ta[be[-1]]+ta[po[0]])/2 if be else ta[0])<7:return'insufficient_data',None
 if(len(be)<6 or len(po)<7 or sp<14)and not up and len(po)<7:return'no_change',None
 if not up:return'spike_recovery',round(o,4)
 p=[s[i]for i in po];r=max(3,len(p)//3);l=m(p[-r:]);mi=m(p[len(p)//3:len(p)-r]or p[:r])
 return('sustained_rise'if l-mi>.15*(P-b)and l>=P-.1*(P-b)else'step_stable'),round(o,4)
os.makedirs(O,exist_ok=True)
for f in sorted(os.listdir(I)):
 if f[-3:]=='.in':
  d=json.loads(open(I+'/'+f).readline())
  try:r=C(d['timestamps'],d['values'])
  except Exception:r='no_change',None
  open(O+'/'+f[:-3]+'.out','w').write(json.dumps({'label':r[0],'onset_time':r[1]})+'\n')
