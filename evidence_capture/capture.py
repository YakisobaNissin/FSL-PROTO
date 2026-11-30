"""Camera-only landmark and prediction evidence, isolated from the main app."""
import argparse
import base64
import hashlib
import json
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import datetime, timezone
from pathlib import Path
from tkinter import ttk

import cv2
import joblib
import mediapipe as mp
import numpy as np
import sklearn

HERE = Path(__file__).resolve().parent
EDGES = [(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(0,17),(17,18),(18,19),(19,20)]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def benchmark(root, active, mode):
    source = root / 'FSL MODELS' / ('FS RBF' if mode == 'Fingerspelling' else 'CONVERSATIONAL') / active.name
    if not source.exists() or digest(source) != digest(active):
        return {'display': 'Unavailable: model not matched', 'model_sha256': digest(active)}
    return {'display': '98.11% (1712/1745 usable images)' if mode == 'Fingerspelling' else '97.59% (81/83 test clips)',
            'source': str(source), 'model_sha256': digest(active), 'scope': 'Recorded dataset test; not current camera accuracy'}


def landmarks(result, mode, settings):
    groups = []
    hands = [('Hand', result.hand_landmarks[0])] if mode == 'Fingerspelling' and result.hand_landmarks else []
    if mode != 'Fingerspelling':
        hands = [('Left hand', result.left_hand_landmarks), ('Right hand', result.right_hand_landmarks)]
    for name, hand in hands:
        if len(hand) == 21:
            points=[[float(p.x), float(p.y), float(p.z)] for p in hand]
            if np.isfinite(points).all():groups.append({'name': name, 'points': points})
    shoulders = []
    if mode != 'Fingerspelling' and len(result.pose_landmarks) > 12:
        nodes = [result.pose_landmarks[i] for i in (11,12)]
        if all((p.visibility or 0) >= settings['shoulder_visibility'] for p in nodes):
            xy = np.array([[p.x,p.y] for p in nodes])
            if np.isfinite(xy).all() and np.linalg.norm(xy[0]-xy[1]) > 1e-6:
                shoulders = [[float(p.x), float(p.y)] for p in nodes]
    return {'hands': groups, 'shoulders': shoulders}


def overlay(raw, nodes, mirror=True, ids=False):
    image = cv2.flip(raw, 1) if mirror else raw.copy()
    h,w = image.shape[:2]
    def point(p):
        return (round((1-p[0] if mirror else p[0])*(w-1)), round(p[1]*(h-1)))
    def label(text, at):
        at=(min(max(at[0]+5,2),max(2,w-110)), min(max(at[1]-6,18),h-3))
        cv2.putText(image,text,at,cv2.FONT_HERSHEY_SIMPLEX,.45,(0,0,0),3,cv2.LINE_AA)
        cv2.putText(image,text,at,cv2.FONT_HERSHEY_SIMPLEX,.45,(255,255,255),1,cv2.LINE_AA)
    for hand in nodes['hands']:
        pts=[point(p) for p in hand['points']]
        for a,b in EDGES:
            cv2.line(image,pts[a],pts[b],(0,0,0),4,cv2.LINE_AA)
            cv2.line(image,pts[a],pts[b],(255,255,255),2,cv2.LINE_AA)
        for i,p in enumerate(pts):
            cv2.circle(image,p,5,(0,0,0),-1)
            cv2.circle(image,p,3,(0,210,255) if i in (0,9) else (255,255,255),-1)
            if ids: label(str(i),p)
        label(hand['name'],pts[0])
    if nodes['shoulders']:
        a,b=map(point,nodes['shoulders']);center=((a[0]+b[0])//2,(a[1]+b[1])//2)
        cv2.line(image,a,b,(0,0,0),5);cv2.line(image,a,b,(255,255,255),2)
        for i,p in zip((11,12),(a,b)):
            cv2.circle(image,p,6,(0,210,255),-1)
            if ids:label('Shoulder '+str(i),p)
        cv2.drawMarker(image,center,(0,210,255),cv2.MARKER_CROSS,18,2)
    return image


class LetterClient:
    def __init__(self, root):
        self.process=subprocess.Popen([str(root/'.venv-letters/Scripts/python.exe'),'-u',str(HERE/'letter_predictor.py'),str(root/'models/fingerspelling')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.responses=queue.Queue()
        def read():
            try:
                for line in self.process.stdout:self.responses.put(json.loads(line))
            finally:self.responses.put({'error':'Letter worker exited.'})
        threading.Thread(target=read,daemon=True).start()
        try:self.reply(30)
        except Exception:
            self.close();raise
    def reply(self, timeout=10):
        try:r=self.responses.get(timeout=timeout)
        except queue.Empty:raise RuntimeError('Letter worker timed out.')
        if 'error' in r:raise RuntimeError(r['error'])
        return r
    def predict(self, x):
        self.process.stdin.write(json.dumps(x.tolist())+'\n');self.process.stdin.flush()
        return self.reply()
    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(3)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
        self.process.stdin.close();self.process.stdout.close()


class Engine(threading.Thread):
    def __init__(self, root, camera):
        super().__init__(daemon=True)
        self.root=root;self.camera=camera;self.commands=queue.Queue();self.output=queue.Queue(maxsize=1)
        self.mode='Fingerspelling';self.camera_on=True;self.frozen=False;self.quit=False
        self.phase='Ready';self.samples=[];self.vectors=[];self.cap=None;self.detector=None;self.letters=None;self.off_status='Camera stopped'
    def send(self, packet):
        try:self.output.get_nowait()
        except queue.Empty:pass
        self.output.put_nowait(packet)
    def reset_detector(self):
        if self.detector:self.detector.close()
        self.last_ms=-1;self.epoch=time.monotonic()
        vision=mp.tasks.vision
        cls=vision.HandLandmarker if self.mode=='Fingerspelling' else vision.HolisticLandmarker
        opts=vision.HandLandmarkerOptions if self.mode=='Fingerspelling' else vision.HolisticLandmarkerOptions
        kwargs={'num_hands':1} if self.mode=='Fingerspelling' else {}
        asset=self.root/'models'/('fingerspelling/hand_landmarker.task' if self.mode=='Fingerspelling' else 'conversational/holistic_landmarker.task')
        self.detector=cls.create_from_options(opts(base_options=mp.tasks.BaseOptions(model_asset_path=str(asset)),running_mode=vision.RunningMode.VIDEO,**kwargs))
    def run(self):
        try:
            sys.path.insert(0,str(self.root))
            from browser_features import letter_features, frame_vector, clip_vector, has_sign_motion, rgb_image
            if sklearn.__version__!='1.7.2':raise RuntimeError('Launch with the app .venv-browser environment (scikit-learn 1.7.2).')
            bundle=self.root/'models/conversational'
            self.settings=json.loads((bundle/'preprocessing.json').read_text(encoding='utf-8'))
            if self.settings['feature_size']!=2128 or self.settings['frame_width']!=133:raise ValueError('Incompatible feature schema.')
            if digest(bundle/'holistic_landmarker.task')!=self.settings['model_sha256']:raise ValueError('Holistic detector hash mismatch.')
            self.sign=joblib.load(bundle/'fsl_conversational_svm.joblib')
            self.labels=json.loads((bundle/'labels.json').read_text(encoding='utf-8'))
            if self.sign.n_features_in_!=2128 or self.sign.classes_.tolist()!=list(range(20)):raise ValueError('Expected the deployed 20-sign model.')
            self.bench={m:benchmark(self.root,self.root/'models'/p,m) for m,p in [('Fingerspelling','fingerspelling/fsl_landmark_svm.joblib'),('Conversational','conversational/fsl_conversational_svm.joblib')]}
            self.identities={}
            for mode,sub,model,asset in [('Fingerspelling','fingerspelling','fsl_landmark_svm.joblib','hand_landmarker.task'),('Conversational','conversational','fsl_conversational_svm.joblib','holistic_landmarker.task')]:
                model_dir=self.root/'models'/sub
                self.identities[mode]={'classifier_file':str(model_dir/model),'classifier_sha256':digest(model_dir/model),'detector_file':str(model_dir/asset),'detector_sha256':digest(model_dir/asset)}
            self.identities['Conversational']['preprocessing']=self.settings
            self.letters=LetterClient(self.root)
            self.reset_detector();next_frame=0
            while not self.quit:
                while not self.commands.empty():
                    action,value=self.commands.get_nowait()
                    if action=='quit':self.quit=True
                    elif action=='camera':
                        self.camera_on=value;self.frozen=False;self.phase='Ready';self.samples=[];self.off_status='Camera stopped'
                        if self.cap:self.cap.release();self.cap=None
                        if value:self.reset_detector()
                    elif action=='mode':
                        self.mode=value;self.phase='Ready';self.frozen=False;self.samples=[];self.reset_detector()
                    elif action=='freeze' and self.phase not in ('Countdown','Recording'):self.frozen=value
                    elif action=='record' and self.camera_on and self.mode=='Conversational':
                        self.frozen=False;self.phase='Countdown';self.deadline=time.monotonic()+2;self.samples=[];self.vectors=[]
                if self.quit:break
                if not self.camera_on:
                    self.send({'status':self.off_status,'mode':self.mode});time.sleep(.08);continue
                if self.cap is None:
                    self.cap=cv2.VideoCapture(self.camera,cv2.CAP_DSHOW)
                    if not self.cap.isOpened():
                        self.cap.release();self.cap=None;self.camera_on=False
                        self.off_status='Camera unavailable. Close other camera apps and select Start camera.'
                        self.send({'status':self.off_status,'mode':self.mode});continue
                    self.cap.set(cv2.CAP_PROP_BUFFERSIZE,1)
                ok,raw=self.cap.read()
                if not ok:
                    self.cap.release();self.cap=None;self.camera_on=False
                    self.off_status='Camera frame unavailable. Select Start camera to retry.'
                    self.send({'status':self.off_status,'mode':self.mode});continue
                now=time.monotonic()
                if self.frozen:time.sleep(.02);continue
                if now<next_frame:continue
                next_frame=now+1/15
                if self.phase=='Countdown' and now>=self.deadline:
                    self.reset_detector();self.phase='Recording';self.record_start=now;self.deadline=now+4
                self.last_ms=max(self.last_ms+1,round((now-self.epoch)*1000))
                result=self.detector.detect_for_video(rgb_image(raw),self.last_ms)
                nodes=landmarks(result,self.mode,self.settings)
                packet={'raw':raw.copy(),'nodes':nodes,'mode':self.mode,'phase':self.phase,'status':'Ready','prediction':None,'benchmark':self.bench[self.mode], 'model_identity':self.identities[self.mode],'captured_at':datetime.now(timezone.utc).isoformat(),'frozen':False}
                if self.mode=='Fingerspelling' and nodes['hands']:
                    packet['prediction']=self.letters.predict(letter_features(result.hand_landmarks[0],raw.shape[1],raw.shape[0]))
                    packet['status']='Instantaneous image prediction'
                elif self.mode=='Fingerspelling':packet['status']='No hand detected'
                elif self.phase=='Countdown':packet['status']=f'Get ready: {max(1,int(self.deadline-now)+1)}'
                elif self.phase=='Recording':
                    self.samples.append((now-self.record_start,raw.copy(),nodes))
                    self.vectors.append(frame_vector(result,raw.shape[1],raw.shape[0],self.settings))
                    packet['status']=f'Recording: {max(0,self.deadline-now):.1f}s remaining'
                    if now>=self.deadline:
                        self.phase='Review';self.frozen=True;packet['phase']='Review';packet['frozen']=True
                        try:
                            x=clip_vector(self.vectors,self.settings)
                            if not has_sign_motion(x,self.settings):raise ValueError('No clear signing movement in this recording.')
                            label=int(self.sign.predict(x[None])[0]);scores=self.sign.decision_function(x[None])[0]
                            gap=float(scores[label]-np.max(np.delete(scores,label)))
                            packet['prediction']={'label':self.labels[str(label)]['label'],'score':gap,'score_type':'Decision-score gap'}
                            packet['status']='Clip prediction (4-second recording)'+(' - review closely' if gap<.5 else '')
                        except ValueError as error:packet['status']=str(error)
                        packet['samples']=list(self.samples)
                else:packet['status']='Ready to record a sign'
                self.send(packet)
        except Exception as error:self.send({'status':'Error: '+str(error),'fatal':True,'mode':self.mode})
        finally:
            if self.cap:self.cap.release()
            if self.detector:self.detector.close()
            if self.letters:self.letters.close()


def frame_readout(image, packet):
    image=image.copy()
    height,width=image.shape[:2]
    pred=packet.get('prediction')
    green=(100,245,100)
    red=(100,100,255)
    low=not pred or pred['score'] < (.60 if packet['mode']=='Fingerspelling' else .5)
    color=red if low else green
    lines=[('Prediction: '+(pred['label'] if pred else 'None'),color)]
    if pred:
        score=(f"Probability: {pred['score']:.1%}" if packet['mode']=='Fingerspelling' else f"Decision-score gap: {pred['score']:.3f}")
        lines.append((score,color))
    status=packet.get('status','')
    if status.startswith('Clip prediction'):
        status='Clip result - review closely' if low else 'Clip result (4 seconds)'
    if status and status not in ('Instantaneous image prediction','Ready','Ready to record a sign'):
        lines.append((status,red if any(x in status.lower() for x in ('no ','error','unavailable','review closely')) else green))
    font=cv2.FONT_HERSHEY_SIMPLEX
    scale=max(.36,min(.48,width/1500))
    max_width=min(width-28,max(210,round(width*.48)))
    wrapped=[]
    for text,line_color in lines:
        part=''
        for word in text.split():
            candidate=(part+' '+word).strip()
            if part and cv2.getTextSize(candidate,font,scale,1)[0][0]>max_width:
                wrapped.append((part,line_color));part=word
            else:part=candidate
        if part:wrapped.append((part,line_color))
    line_height=max(18,round(scale*42))
    box_width=min(width-16,max([cv2.getTextSize(t,font,scale,1)[0][0] for t,c in wrapped]+[100])+20)
    bottom=min(height-8,18+line_height*len(wrapped))
    region=image[8:bottom,8:8+box_width]
    shade=region.copy();shade[:]=(18,18,18)
    image[8:bottom,8:8+box_width]=cv2.addWeighted(shade,.90,region,.10,0)
    for i,(text,line_color) in enumerate(wrapped):
        y=25+i*line_height
        if y<bottom-2:cv2.putText(image,text,(16,y),font,scale,line_color,1,cv2.LINE_AA)
    return image


def save_capture(packet, folder, mirror, ids):
    if 'raw' not in packet:raise ValueError('No camera frame to save.')
    folder.mkdir(parents=True,exist_ok=False)
    annotated=overlay(packet['raw'],packet['nodes'],mirror,ids)
    if not cv2.imwrite(str(folder/'original_frame.png'),packet['raw']):raise OSError('Could not save frame.')
    cv2.imwrite(str(folder/'landmarks.png'),annotated)
    capture=frame_readout(annotated,packet)
    if not cv2.imwrite(str(folder/'capture.png'),capture):raise OSError('Could not save capture.')
    meta={k:v for k,v in packet.items() if k not in ('raw','samples')}
    meta.update({'preview_mirrored':mirror,'node_ids_visible':ids,'source':'Live webcam','saved_at':datetime.now(timezone.utc).isoformat()})
    meta['sample_timestamps']=[]
    if packet.get('samples'):
        (folder/'clip_frames').mkdir()
        for i,(stamp,frame,nodes) in enumerate(packet['samples']):
            if not cv2.imwrite(str(folder/'clip_frames'/f'{i:04}.png'),frame):raise OSError('Could not save clip frame.')
            meta['sample_timestamps'].append({'file':f'clip_frames/{i:04}.png','elapsed_seconds':stamp,'landmarks':nodes})
    (folder/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')


class Window:
    def __init__(self, root, camera):
        self.ui=tk.Tk();self.ui.title('FSL Evidence Capture');self.ui.geometry('1280x850');self.ui.minsize(900,650)
        self.engine=Engine(root,camera);self.packet=None;self.hold=False;self.closed=False
        self.mode=tk.StringVar(value='Fingerspelling');self.ids=tk.BooleanVar();self.mirror=tk.BooleanVar(value=True)
        style=ttk.Style();style.configure('TButton',padding=10,font=('Segoe UI',11));style.configure('TLabel',font=('Segoe UI',11))
        controls=ttk.Frame(self.ui,padding=12);controls.pack(fill='x')
        for name in ['Fingerspelling','Conversational']:
            ttk.Radiobutton(controls,text=name,variable=self.mode,value=name,command=self.change_mode).pack(side='left',padx=6)
        self.camera_button=ttk.Button(controls,text='Stop camera',command=self.camera);self.camera_button.pack(side='left',padx=6)
        self.record=ttk.Button(controls,text='Record sign',command=lambda:self.command('record',None));self.record.pack(side='left',padx=6)
        self.freeze=ttk.Button(controls,text='Freeze',command=self.pause);self.freeze.pack(side='left',padx=6)
        self.save=ttk.Button(controls,text='Save capture',command=self.save_now);self.save.pack(side='left',padx=6)
        opts=ttk.Frame(self.ui,padding=(12,0));opts.pack(fill='x')
        ttk.Checkbutton(opts,text='Show node IDs',variable=self.ids,command=self.draw).pack(side='left',padx=6)
        ttk.Checkbutton(opts,text='Mirror preview',variable=self.mirror,command=self.draw).pack(side='left',padx=6)
        body=ttk.Frame(self.ui,padding=12);body.pack(fill='both',expand=True)
        self.preview=tk.Label(body,bg='#182521',text='Opening camera...',fg='white');self.preview.pack(side='left',fill='both',expand=True)
        self.message=ttk.Label(self.ui,text='',padding=12,wraplength=1100);self.message.pack(fill='x')
        self.ui.protocol('WM_DELETE_WINDOW',self.close);self.ui.bind('<Escape>',lambda e:self.close());self.ui.after(70,self.poll)
        self.engine.start()
    def command(self,action,value):self.engine.commands.put((action,value))
    def change_mode(self):
        self.hold=False;self.packet=None;self.preview.configure(image='',text='Switching mode...');self.command('mode',self.mode.get())
    def camera(self):
        on=self.camera_button['text']=='Start camera';self.hold=False;self.packet=None;self.command('camera',on)
        self.camera_button.configure(text='Stop camera' if on else 'Start camera')
    def pause(self):
        if self.packet:
            frozen=not self.packet.get('frozen',False);self.hold=frozen;self.command('freeze',frozen);self.packet['frozen']=frozen;self.draw()
    def draw(self):
        if not self.packet or 'raw' not in self.packet:return
        p=self.packet;im=frame_readout(overlay(p['raw'],p['nodes'],self.mirror.get(),self.ids.get()),p)
        width=max(100,self.preview.winfo_width());height=max(100,self.preview.winfo_height());scale=min(width/im.shape[1],height/im.shape[0])
        im=cv2.resize(im,(max(1,round(im.shape[1]*scale)),max(1,round(im.shape[0]*scale))))
        self.photo=tk.PhotoImage(data=base64.b64encode(cv2.imencode('.png',im)[1]).decode('ascii'))
        self.preview.configure(image=self.photo,text='')
        self.freeze.configure(text='Resume' if p.get('frozen') else 'Freeze')
    def save_now(self):
        if not self.packet or 'raw' not in self.packet:return
        self.hold=True;self.command('freeze',True);self.packet['frozen']=True
        folder=HERE/'captures'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        try:save_capture(self.packet,folder,self.mirror.get(),self.ids.get());self.message.configure(text='Saved '+str(folder))
        except Exception as error:self.message.configure(text='Save failed: '+str(error))
        self.draw()
    def poll(self):
        if self.closed:return
        try:
            packet=self.engine.output.get_nowait()
            if packet['mode']==self.mode.get() and (not self.hold or 'raw' not in packet):
                self.packet=packet;self.draw()
                if packet.get('frozen'):self.hold=True
                if 'raw' not in packet:
                    self.preview.configure(image='',text=packet['status'])
                    if not packet.get('fatal'):self.camera_button.configure(text='Start camera')
        except queue.Empty:pass
        busy=bool(self.packet and self.packet.get('phase') in ('Countdown','Recording'))
        self.record.configure(state='normal' if self.mode.get()=='Conversational' and not busy and self.packet and 'raw' in self.packet else 'disabled')
        for button in (self.freeze,self.save):button.configure(state='disabled' if busy or not self.packet or 'raw' not in self.packet else 'normal')
        self.ui.after(70,self.poll)
    def close(self):
        self.closed=True;self.command('quit',None);self.ui.withdraw()
        def finish():
            if self.engine.is_alive():self.ui.after(100,finish)
            else:self.ui.destroy()
        finish()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--app-root',type=Path,default=HERE.parent);parser.add_argument('--camera',type=int,default=0)
    args=parser.parse_args();window=Window(args.app_root.resolve(),args.camera);window.ui.mainloop()
