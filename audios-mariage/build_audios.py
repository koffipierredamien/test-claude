import subprocess, re, os, shutil
W='/tmp/claude-0/s/902224126889/scratchpad/wav'
B='/tmp/claude-0/s/902224126889/scratchpad/build'
OUT='/home/user/test-claude/audios-mariage'
TARGET=-14.0
def run(a): subprocess.run(a,check=True)
def lufs(p):
    e=subprocess.run(['ffmpeg','-hide_banner','-i',p,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
    s=e[e.rfind('Summary'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS',s).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+) dBFS',s).group(1))
# (id, name, raw, start, end, fadein, fadeout)
SEG=[('01','Mime-1_Seul-avec-Dieu-instrumental_23m10s',1,16.1,37.75,2.0,2.5),
     ('02','Mime-2_Chorale-liturgique-du-Jubile_2m29s-2m44s',2,11.9,26.9,0.4,1.5),
     ('03','Mime-3_Wouhooo-Jesus-a-gagne_0m15s-0m30s',4,0.8,15.8,0.4,1.5),
     ('04','Danse-1_Iyo-ANHAF_0m16s-0m32s',3,0.0,16.0,0.3,1.2),
     ('05','Danse-2_Malumbi-Nzebi_5m09s-5m22s',5,0.0,12.7,0.3,1.2),
     ('06','Danse-3_Tsangue_1m00s-1m30s',6,0.0,29.4,0.3,1.5),
     ('07','Danse-4_Chorale-Voix-de-Sinai-Mboura_1m31s-2m00s',7,1.1,30.1,0.4,1.5),
     ('08','Danse-5_Nzebi-Bubwe-Vanessah-B_complet',8,0.10,219.0,0.2,2.0)]
os.makedirs(B,exist_ok=True)
norm={}
for sid,name,raw,s,e,fi,fo in SEG:
    cut=f'{B}/{sid}_cut.wav'
    run(['ffmpeg','-v','error','-y','-i',f'{W}/raw{raw}.wav','-ss',str(s),'-to',str(e),'-af','highpass=f=25','-c:a','pcm_f32le',cut])
    L,_=lufs(cut); g=TARGET-L
    n=f'{B}/{sid}_norm.wav'  # normalized, no fades (for medleys)
    run(['ffmpeg','-v','error','-y','-i',cut,'-af',f'volume={g:.2f}dB,alimiter=limit=0.891:attack=5:release=80:level=false','-c:a','pcm_f32le',n])
    norm[sid]=(n,e-s,fi,fo)
    print(sid,'src LUFS',L,'gain',round(g,2),'dur',round(e-s,2))
def export(src,base):
    os.makedirs(os.path.dirname(base),exist_ok=True)
    run(['ffmpeg','-v','error','-y','-i',src,'-ar','44100','-c:a','pcm_s16le','-af','aresample=44100:dither_method=triangular',base+'.wav'])
    run(['ffmpeg','-v','error','-y','-i',src,'-ar','44100','-c:a','libmp3lame','-b:a','320k',base+'.mp3'])
PAD_IN=1.0; PAD_OUT=2.0
# individual tracks: fades + padding
for sid,name,*_ in SEG:
    n,d,fi,fo=norm[sid]
    f=f'{B}/{sid}_final.wav'
    run(['ffmpeg','-v','error','-y','-i',n,'-af',
         f'afade=t=in:st=0:d={fi}:curve=qsin,afade=t=out:st={d-fo:.3f}:d={fo}:curve=qsin,adelay={int(PAD_IN*1000)}:all=1,apad=pad_dur={PAD_OUT}',
         '-c:a','pcm_f32le',f])
    export(f,f'{OUT}/Audios-individuels/{sid}_{name}')
def medley(ids,out,xf=1.0):
    ins=[];fl=[]
    for i,sid in enumerate(ids):
        ins+=['-i',norm[sid][0]]
    prev='[0:a]'
    for i in range(1,len(ids)):
        lab=f'[x{i}]'; fl.append(f'{prev}[{i}:a]acrossfade=d={xf}:c1=qsin:c2=qsin{lab}'); prev=lab
    first=norm[ids[0]]; last=norm[ids[-1]]
    total=sum(norm[s][1] for s in ids)-xf*(len(ids)-1)
    fl.append(f'{prev}afade=t=in:st=0:d={first[2]}:curve=qsin,afade=t=out:st={total-last[3]:.3f}:d={last[3]}:curve=qsin,adelay={int(PAD_IN*1000)}:all=1,apad=pad_dur={PAD_OUT}[o]')
    m=f'{B}/{os.path.basename(out)}.wav'
    run(['ffmpeg','-v','error','-y',*ins,'-filter_complex',';'.join(fl),'-map','[o]','-c:a','pcm_f32le',m])
    export(m,out); print(out,round(total+PAD_IN+PAD_OUT,2),'s', lufs(out+'.wav'))
medley(['01','02','03'],f'{OUT}/MIME_montage-complet')
medley(['04','05','06','07','08'],f'{OUT}/DANSE_montage-complet')
for f in sorted(os.listdir(f'{OUT}/Audios-individuels')):
    if f.endswith('.wav'): print(f, lufs(f'{OUT}/Audios-individuels/{f}'))
