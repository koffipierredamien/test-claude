import subprocess, re, os, shutil
W='/tmp/claude-0/s/902224126889/scratchpad/wav2'
B='/tmp/claude-0/s/902224126889/scratchpad/build2'
OUT='/home/user/test-claude/audios-mariage'
TARGET=-14.0; H=3.0           # marge musicale avant/après chaque extrait (s)
PAD_IN=0.5; PAD_OUT=1.0       # silence au tout début / à la toute fin du fichier
def run(a): subprocess.run(a,check=True)
def t(s):
    p=s.split(':'); return sum(float(x)*60**i for i,x in enumerate(reversed(p)))
def lufs(p):
    e=subprocess.run(['ffmpeg','-hide_banner','-i',p,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
    s=e[e.rfind('Summary'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS',s).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+) dBFS',s).group(1))
def dur(p): return float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout)
# id, nom, fichier, début, fin (None = morceau entier)
SEG=[('01','Seul-avec-Dieu-instrumental_23m10s-23m46s',4,'23:10','23:46'),
     ('02','Chorale-liturgique-du-Jubile_2m29s-2m44s',3,'2:29','2:44'),
     ('03','Wouhooo-Jesus-a-gagne_1m15s-1m30s',9,'1:15','1:30'),
     ('04','Iyo-ANHAF_0m16s-0m32s',1,'0:16','0:32'),
     ('05','Malumbi-Nzebi_5m09s-5m22s',2,'5:09','5:22'),
     ('06','Tsangue_1m00s-1m30s',5,'1:00','1:30'),
     ('07a','Chorale-Voix-de-Sinai-Mboura_1m31s-2m00s',6,'1:31','2:00'),
     ('07b','Chorale-Voix-de-Sinai-Mboura_4m29s-4m46s',6,'4:29','4:46'),
     ('08','Nzebi-Bubwe-Vanessah-B_complet',7,None,None)]
os.makedirs(B,exist_ok=True); norm={}
for sid,name,src,a,b in SEG:
    p=f'{W}/{src}.wav'
    if a is None:  # morceau entier : on retire juste le silence numérique
        s,e,hi,ho=0.10,min(dur(p),219.3),0.3,3.0
    else:
        s,e=t(a)-H,t(b)+H; hi=ho=H
    cut=f'{B}/{sid}_cut.wav'
    run(['ffmpeg','-v','error','-y','-ss',f'{s:.3f}','-to',f'{e:.3f}','-i',p,'-af','highpass=f=25','-c:a','pcm_f32le',cut])
    L,_=lufs(cut); g=TARGET-L
    n=f'{B}/{sid}_norm.wav'
    run(['ffmpeg','-v','error','-y','-i',cut,'-af',f'volume={g:.2f}dB,alimiter=limit=0.891:attack=5:release=80:level=false','-c:a','pcm_f32le',n])
    norm[sid]=(n,dur(n),hi,ho); print(sid,'LUFS src',L,'gain',round(g,2),'durée',round(dur(n),2))
def export(src,base):
    os.makedirs(os.path.dirname(base),exist_ok=True)
    run(['ffmpeg','-v','error','-y','-i',src,'-af','aresample=44100:dither_method=triangular','-c:a','pcm_s16le',base+'.wav'])
    run(['ffmpeg','-v','error','-y','-i',src,'-ar','44100','-c:a','libmp3lame','-b:a','320k',base+'.mp3'])
def tail(d,hi,ho): return (f'afade=t=in:st=0:d={hi}:curve=hsin,afade=t=out:st={d-ho:.3f}:d={ho}:curve=hsin,'
                           f'adelay={int(PAD_IN*1000)}:all=1,apad=pad_dur={PAD_OUT}')
shutil.rmtree(f'{OUT}/Audios-individuels',ignore_errors=True)
for sid,name,*_ in SEG:
    n,d,hi,ho=norm[sid]; f=f'{B}/{sid}_final.wav'
    run(['ffmpeg','-v','error','-y','-i',n,'-af',tail(d,hi,ho),'-c:a','pcm_f32le',f])
    export(f,f'{OUT}/Audios-individuels/{sid}_{name}')
OV=1.5  # chevauchement entre deux morceaux : A finit de s'éteindre pendant que B monte doucement
def medley(ids,out):
    # chaque morceau garde sa montée / descente en S (hsin) de 3 s ; on les superpose
    # seulement sur la fin des fondus, sans jamais avoir deux musiques fortes en même temps.
    ins=[];fl=[];pos=PAD_IN;labels=[]
    for k,sid in enumerate(ids):
        n,d,hi,ho=norm[sid]
        if k:
            pd,po=norm[ids[k-1]][1],norm[ids[k-1]][3]
            pos+=pd-(OV if hi>=1 else 1.0)
        ins+=['-i',n]
        fl.append(f'[{k}:a]afade=t=in:st=0:d={hi}:curve=hsin,afade=t=out:st={d-ho:.3f}:d={ho}:curve=hsin,adelay={int(round(pos*1000))}:all=1[s{k}]')
        labels.append(f'[s{k}]'); print(f'  {sid} placé à {pos:.2f}s, passage demandé à {pos+(hi if hi>=1 else 0):.2f}s')
    fl.append(''.join(labels)+f'amix=inputs={len(ids)}:normalize=0:duration=longest,alimiter=limit=0.891:attack=5:release=80:level=false,apad=pad_dur={PAD_OUT}[o]')
    m=f'{B}/{os.path.basename(out)}.wav'
    run(['ffmpeg','-v','error','-y',*ins,'-filter_complex',';'.join(fl),'-map','[o]','-c:a','pcm_f32le',m])
    export(m,out); print(os.path.basename(out),f'{dur(out+".wav"):.1f}s',lufs(out+'.wav'))
for old in ('MIME_montage-complet','DANSE_montage-complet'):
    for ext in ('.wav','.mp3'):
        if os.path.exists(f'{OUT}/{old}{ext}'): os.remove(f'{OUT}/{old}{ext}')
medley(['01','02','03','04','05','06','07a','07b','08'],f'{OUT}/MARIAGE_piste-unique')
for f in sorted(os.listdir(f'{OUT}/Audios-individuels')):
    if f.endswith('.wav'): print(f, f'{dur(OUT+"/Audios-individuels/"+f):.1f}s', lufs(f'{OUT}/Audios-individuels/{f}'))
