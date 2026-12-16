# Uso: python3 scripts/atualizar_inventario_vms.py 20261216_272.xlsx  (arquivo em /mnt/user-data/uploads)
import openpyxl,glob,re,json,sys,collections
f=glob.glob('/mnt/user-data/uploads/*'+sys.argv[1])[0]
fname='Inventario_OpenStack_'+sys.argv[1]
ws=openpyxl.load_workbook(f,read_only=True)['Inventário VMs']
rows=[r for r in ws.iter_rows(min_row=4,values_only=True) if r[0]]
pub=lambda ips:' '.join(ip for ip in re.findall(r'\d+\.\d+\.\d+\.\d+',ips or '') if ip.startswith(('45.225.','200.218.')))
p='paginas/controle-vms-cloud2.html'
s=open(p).read()
m=re.search(r'(<script type="application/json" id="seed">)(.*?)(</script>)',s,re.S)
d=json.loads(m.group(2))
old={(v[0],v[1],v[3]):v for v in d['inv']['vms']}
new=[];novos=[];mud=[]
for r in rows:
    key=(r[0],r[1],r[5]);o=old.get(key)
    isnew=o is None; chg=(o is not None and o[4]!=r[6])
    if isnew: novos.append(key)
    if chg: mud.append((key,o[4],r[6]))
    new.append([r[0],r[1],r[4],r[5],r[6],r[8],pub(r[9]),r[9] or '',1 if isnew else 0,1 if chg else 0,r[7] or ''])
nk={(v[0],v[1],v[3]) for v in new}
gone=[k for k in old if k not in nk]
dt=re.search(r'(\d{4})(\d{2})(\d{2})',sys.argv[1]).groups()
ts=openpyxl.load_workbook(f,read_only=True).properties.created
d['inv']={'date':'-'.join(dt),'ts':ts.strftime('%Y-%m-%dT%H:%M:%SZ') if ts else '','file':fname,'vms':new}
d['rv']=d.get('rv',3)+1; d['seedId']=fname+'#'+str(d['rv'])  # muda a cada atualização: o navegador descarta o cache antigo e mantém as notas
js=json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
open(p,'w').write(s[:m.start(2)]+js+s[m.end(2):])
print('total',len(new),'novos',len(novos),'sairam',len(gone),'mudou',len(mud),collections.Counter(v[4] for v in new))
for k in novos: print('NOVA',k)
for k in gone: print('SAIU',k,'(nota mantida)' if '|'.join(k) in d['notes'] else '')
for k,a,b in mud: print('MUDOU',k[2],a,'->',b)
