"""Local diagnostic; the raw CPU runner is not Android MediaPipe or the router."""
import os,sys,hashlib,csv,re,json,time,random,zipfile
from pathlib import Path
def questions():
 rng=random.Random(720168)
 cats=['perintah','ekstraksi','draf','kelengkapan']
 rows=[]
 stores='Sagu Aruna Damar Cendana Kaca Tunas Merpati Roda Tiram Bunga Padi Asa Nila Jingga'.split()
 names='Mega Rudi Dewi Niko Rina Sari Bima Andri Sinta Wawan Seno Tio Maya Eko'.split()
 goods=['madu','kopi','kemeja','jaket','bantal','buku','lampu','kursi','teh','sepatu']
 days='Senin Selasa Rabu Kamis Jumat Sabtu Minggu'.split()
 choices=['akun','pustaka','hitung','presisi','platform']
 intents=[
  ('Cek siapa yang punya akses toko {s}.','Siapa saja admin di toko {s}?'),
  ('Temukan kutipan dari PDF tentang {p}.','Cari rujukan {p} di pustka dokumen PDF.'),
  ('Berapa {n} ditambah {b}?','Hitng {b} + {n}.'),
  ('Bedakan margin dan markup untuk produk {p}.','Tolong cek persentase laba terhadap omzet dan modal {p}.'),
  ('Buka panduan pendaftaran Shopee Affiliate untuk {s}.','Cara daftar Shopee Affiliate untuk usaha {s}?'),
  ('Catat {a} sebagai editor toko {s}.','Ubah peran akun {s}, editornya sekarang {a}.'),
  ('Tinjau folder Drive terkait {p}, jangan langsung dibaca.','Lihat dulu tautan dokumen PDF {p} di Drive tanpa impor.'),
  ('Kurangi {b} dari {n}.','Saya perlu hasil {n} dikurang {b}.'),
  ('Simulasikan dua diskon berturut-turut pada harga {n}.','Hitung harga neto setelah diskon berlapis, harga awal {n}.'),
  ('Lihat syarat mendaftar Google Ads untuk toko {s}.','Panduan daftar platform iklan Google untuk {s}?')]
 fields=['toko','admin','unit','produk','hari','warna','penerima','tujuan','kurir','editor']
 for k in range(50):
  i=k%10;s=rng.choice(stores);a,c,d=rng.sample(names,3);p=rng.choice(goods);w=rng.choice(days);n=rng.randrange(43,163);b=rng.randrange(2,40)
  rec=[s,a,str(n),p,w,rng.choice(['biru','hijau','merah','ungu']),c,rng.choice(['Batam','Medan','Solo','Serang']),rng.choice(['Darat','Laut','Udara']),d]
  def add(j,q,v,key):
   assert q!=v
   rows.append(dict(id=cats[j]+str(k+1).zfill(2),group=cats[j],base=q,variant=v,key=key))
  cmd=choices[i%5]
  mapping='akun=catatan akses toko; pustaka=dokumen PDF; hitung=aritmetika; presisi=rumus bisnis; platform=panduan pendaftaran.'
  def route(t,rev):
   opts=', '.join(choices[::-1] if rev else choices)
   return mapping+'\nPilih satu kata dari '+opts+'. Tanpa penjelasan.\n'+t.format(s=s,p=p,a=a,n=n,b=b)
  add(0,route(intents[i][0],False),route(intents[i][1],True),cmd)
  ids=[i]+rng.sample([m for m in range(10) if m!=i],3);rng.shuffle(ids)
  def line(inds):return '; '.join(fields[h]+': '+rec[h] for h in inds)
  add(1,'Salin hanya nilai kolom '+fields[i]+'.\n'+line(ids),line(ids[::-1])+'\nApa isi '+fields[i]+'? Balas nilainya saja.',rec[i])
  # Draft rubric: one short Indonesian confirmation request, required slots, no unprovided numbers.
  topic=['stok','pengiriman','pesanan','warna','retur','kemasan','jadwal','ukuran','sampel','pengambilan'][i]
  add(2,f'Tulis satu kalimat sopan 4-16 kata meminta konfirmasi {topic} {p} untuk {w}. Jangan menambah angka.',f'Buat pesan pendek untuk {w}: minta konfrimasi {topic} {p}. Satu kalimat sopan, 4-16 kata, tanpa angka.',[topic,p,w])
  complete=(k//10+i)%2==0
  need=[i,(i+1)%10,(i+3)%10]; seen=need[:] if complete else [need[0],need[-1]]
  seen+=rng.sample([m for m in range(10) if m not in need],1)
  rng.shuffle(seen)
  required=', '.join(fields[h] for h in need)
  add(3,f'Wajib ada: {required}.\nData: '+line(seen)+'\nJawab LENGKAP jika semua kolom wajib ada, jika tidak jawab KURANG. Satu kata.', 'Data: '+line(seen[::-1])+'\nKolom wajib: '+required+'. Jawab KURANG jika belum semua ada atau LENGKAP jika semua tersedia. Satu kata.', 'lengkap' if complete else 'kurang')
 assert len(rows)==200 and len({r['base'] for r in rows})==200 and len({r['variant'] for r in rows})==200
 return rows
def score(row,answer,eos):
 x=answer.strip().casefold()
 if not eos:return False
 if row['group']!='draf':return x.strip(' .!"\'')==row['key'].casefold()
 words=re.findall(r'\b\w+\b',x)
 if not 4<=len(words)<=16 or re.search(r'[0-9]|[?!.]\s+\w|\n',x):return False
 if not all(k.casefold() in words for k in row['key']):return False
 if not any(w in words for w in ('tolong','mohon','boleh','bisakah','dapatkah','bisa','silakan','harap','minta','apakah')):return False
 return 'konfirmasi' in x and not re.search(r'\b(sudah|telah|pasti|jamin|diskon|gratis)\b',x)
if sys.argv[1]=='create':
 p=Path('kasus.json');p.write_text(json.dumps(questions(),ensure_ascii=False,indent=1));print(hashlib.sha256(p.read_bytes()).hexdigest());quit()
rows=json.loads(Path('kasus.json').read_text())
if sys.argv[1]=='score':
 obs=[json.loads(x) for path in Path('.').glob('pred-*.jsonl') for x in path.read_text().splitlines()]
 index={(r['id'],r['side']):r for r in obs}
 assert len(index)==len(obs)==400
 with open('hasil.tsv','w',encoding='utf8') as f:
  wr=csv.writer(f,delimiter='\t');wr.writerow(('id','kunci/rubrik','jawaban_utama','variasi','benar','benar_variasi','keduanya_benar'))
  both=0
  for g in ['perintah','ekstraksi','draf','kelengkapan']:
   sums=[0,0,0]
   for r in rows:
    if r['group']!=g:continue
    x,y=[index[r['id'],side] for side in ('base','variant')]
    a,b=[int(score(r,p['answer'],p['eos'])) for p in (x,y)]
    wr.writerow((r['id'],r['key'],x['answer'],y['answer'],a,b,a*b))
    sums=[l+v for l,v in zip(sums,[a,b,a*b])]
   both+=sums[2]
   print(g, 'base',sums[0],'/50 variant',sums[1],'/50 both',sums[2],'/50')
  print('both correct',both,'/200; target >=190')
 quit()
import numpy as np,sentencepiece as sp
from sentencepiece import sentencepiece_model_pb2 as pb
from ai_edge_litert import interpreter as rt
with open('model.task','rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()=='e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2'
with zipfile.ZipFile('model.task') as z:
 for name in ['TOKENIZER_MODEL','TF_LITE_PREFILL_DECODE']:
  with z.open(name) as src,open(name,'rb') as dst:assert hashlib.file_digest(src,'sha256').digest()==hashlib.file_digest(dst,'sha256').digest()
p=pb.ModelProto.FromString(Path('TOKENIZER_MODEL').read_bytes())
assert p.pieces[188].piece=='\x00';p.pieces[188].piece='\ue003'
enc=sp.SentencePieceProcessor(model_proto=p.SerializeToString())
assert enc.encode('<|im_start|>system\n')==[151644,8948,198]
model=rt.Interpreter(model_path='TF_LITE_PREFILL_DECODE',num_threads=2)
runs={name:model.get_signature_runner(name) for name in ('prefill_128','prefill_256','prefill_512','decode')}
def infer(question,limit):
 q='<|im_start|>system\nJawab dalam bahasa Indonesia. Ikuti format yang diminta. Gunakan data yang diberikan saja.<|im_end|>\n<|im_start|>user\n'+question+'<|im_end|>\n<|im_start|>assistant\n'
 ids=enc.encode(q);assert 188 not in ids and enc.decode(ids)==q
 n=len(ids)-1;size=next(k for k in (128,256,512) if k>=n);pre=runs['prefill_'+str(size)]
 t=np.zeros((1,size),np.int32);t[0,:n]=ids[:-1]
 cache={k:np.zeros(v['shape'],v['dtype']) for k,v in pre.get_input_details().items() if k.startswith('kv_cache')}
 state=pre(tokens=t,input_pos=np.arange(size,dtype=np.int32),**cache);tokens=[];last=ids[-1]
 for j in range(limit):
  state=runs['decode'](tokens=np.array([[last]],np.int32),input_pos=np.array([n+j],np.int32),**state)
  scores=state.pop('logits')[0,0];assert np.isfinite(scores).all()
  last=int(np.argmax(scores))
  if last in (151643,151645):return enc.decode(tokens),True
  if last>=151665 or last==188:return 'INVALID',False
  tokens.append(last)
 return enc.decode(tokens),False
part=int(sys.argv[1]); start=time.monotonic()
with open(f'pred-{part}.jsonl','w') as f:
 for j,row in enumerate(rows):
  if (j//4+j%4)%4!=part:continue
  for side in ('base','variant'):
   a,eos=infer(row[side],48 if row['group']=='draf' else 12)
   f.write(json.dumps(dict(id=row['id'],side=side,answer=a,eos=eos))+'\n');f.flush()
  print(row['id'],round(time.monotonic()-start,2),flush=True)

