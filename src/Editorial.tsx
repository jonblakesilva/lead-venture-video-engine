import React, {useEffect, useState} from 'react';
import {
  AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, cancelRender,
  continueRender, delayRender, interpolate, staticFile, useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import type {Word} from './Captions';

export type Insert = {
  start: number;
  end: number;
  video: string;
  offset?: number;
  zoom?: number;
  source: string;
  license: string;
  approved: boolean;
};
export type EditorialProps = {
  video: string;
  durationSeconds: number;
  words: Word[];
  breaks: number[];
  title: [string,string];
  titleEnd: number;
  accent: string;
  mark?: string;
  displayFont?: string;
  bodyFont?: string;
  strike?: number;
  inserts: Insert[];
};

const ease = (frame: number, start: number, length: number) =>
  1-Math.pow(1-interpolate(frame,[start,start+length],[0,1],
    {extrapolateLeft:'clamp',extrapolateRight:'clamp'}),3);

const FontGate: React.FC<Pick<EditorialProps,'displayFont'|'bodyFont'>> = ({displayFont,bodyFont})=>{
  const [handle] = useState(()=>delayRender('Loading editorial fonts'));
  useEffect(()=>{
    const faces:FontFace[]=[];
    const load = async (file:string|undefined, name:string, weight:string)=>{
      if(!file)return;
      const face = new FontFace(name,'url('+JSON.stringify(staticFile(file))+')',{weight});
      await face.load();
      (document.fonts as unknown as Set<FontFace>).add(face);
      faces.push(face);
    };
    Promise.all([load(displayFont,'SpotDisplay','800'),load(bodyFont,'SpotBody','800')])
      .then(()=>continueRender(handle)).catch(cancelRender);
    return ()=>faces.forEach(face=>(document.fonts as unknown as Set<FontFace>).delete(face));
  },[displayFont,bodyFont,handle]);
  return null;
};

const Opening:React.FC<Pick<EditorialProps,'title'|'titleEnd'|'accent'>>=({title,titleEnd,accent})=>{
  const f=useCurrentFrame();
  const {fps}=useVideoConfig();
  const exit=ease(f,titleEnd*fps-7,7);
  if(exit>=1)return null;
  return <AbsoluteFill style={{opacity:1-exit,transform:'translateY('+(-60*exit)+'px)'}}>
    <div style={{position:'absolute',left:80,top:243,fontFamily:'SpotDisplay,Arial,sans-serif',
      fontWeight:800,letterSpacing:'-.065em',lineHeight:.96,textShadow:'0 5px 26px #050f2470'}}>
      {title.map((line,i)=>{
        const enter=ease(f,i*4-2,12);
        return <div key={i} style={{fontSize:Math.min(i?185:136,Math.floor(1620/line.length)),
          color:i?accent:'white',opacity:enter,transform:'translateY('+(1-enter)*90+'px)'}}>
          {line}
        </div>;
      })}
      <svg width="858" height="80" viewBox="0 0 858 80" style={{marginTop:-8}}>
        <path d="M12 52 Q328 -6 799 26 Q810 27 802 29 L582 52"
          fill="none" stroke="white" strokeWidth="10" strokeLinecap="round"
          strokeLinejoin="round" pathLength="1" strokeDasharray="1" strokeDashoffset={1-ease(f,11,18)}/>
      </svg>
    </div>
  </AbsoluteFill>;
};

const Subtitles:React.FC<Pick<EditorialProps,'words'|'breaks'|'accent'|'strike'>>=({words,breaks,accent,strike})=>{
  const f=useCurrentFrame();
  const {fps}=useVideoConfig();
  const t=f/fps;
  if(!words.length)return null;
  const starts=[0,...breaks];
  const group=starts.findIndex((a,i)=>words[a].start<=t&&
    t<Math.min(words[starts[i+1]]?.start??Infinity,words[(starts[i+1]??words.length)-1].end+.13));
  if(group<0)return null;
  const first=starts[group];
  const chunk=words.slice(first,starts[group+1]);
  const length=chunk.map(w=>w.text).join(' ').length;
  const enter=ease(f,words[first].start*fps-1,5);
  return <div style={{position:'absolute',top:1328,left:58,width:926,height:208,
    display:'flex',justifyContent:'center',alignItems:'center',flexWrap:'wrap',alignContent:'center',
    fontFamily:'SpotBody,Arial,sans-serif',fontWeight:800,letterSpacing:'-.042em',fontSize:length<=13?104:length<=21?83:72,
    lineHeight:1.12,columnGap:19,color:'white',textShadow:'0 3px 16px #080b18aa',
    transform:'translateY('+(1-enter)*24+'px)'}}>
    {chunk.map((word,i)=>{
      const active=t>=word.start&&t<(chunk[i+1]?.start??Infinity);
      const cross=first+i===strike;
      return <span key={i} style={{position:'relative',color:active&&!cross?accent:'white'}}>
        {word.text}
        {cross&&<svg style={{position:'absolute',left:'-4%',top:'23%',width:'108%',height:'58%'}} viewBox="0 0 300 50" preserveAspectRatio="none">
          <path d="M5 39 Q118 21 294 10" fill="none" stroke={accent} strokeWidth={10} strokeLinecap="round"
            pathLength="1" strokeDasharray="1" strokeDashoffset={1-ease(f,word.start*fps-2,6)}/>
        </svg>}
      </span>;
    })}
  </div>;
};

const Footage:React.FC<{insert:Insert}>=({insert})=>{
  const frame=useCurrentFrame();
  const {fps}=useVideoConfig();
  const scale=1+((insert.zoom??1)-1)*ease(frame,0,(insert.end-insert.start)*fps);
  return <AbsoluteFill style={{overflow:'hidden'}}>
    <OffthreadVideo src={staticFile(insert.video)} muted startFrom={Math.round((insert.offset??0)*fps)}
      style={{width:'100%',height:'100%',objectFit:'cover',transform:'scale('+scale+')'}}/>
  </AbsoluteFill>;
};

export const Editorial:React.FC<EditorialProps>=(props)=>{
  const {fps}=useVideoConfig();
  const f=useCurrentFrame();
  const inserts=props.inserts;
  const covered=inserts.some(s=>Math.round(s.start*fps)<=f&&f<Math.round(s.end*fps));
  const baseZoom=1.04+.10*ease(f,0,props.titleEnd*fps);
  return <AbsoluteFill style={{background:'#101724',overflow:'hidden'}}>
    <FontGate displayFont={props.displayFont} bodyFont={props.bodyFont}/>
    <Audio src={staticFile(props.video)}/>
    {!covered&&<OffthreadVideo muted src={staticFile(props.video)}
      style={{width:'100%',height:'100%',objectFit:'cover',filter:'contrast(1.07) saturate(1.13)',
        transform:'scale('+(f<props.titleEnd*fps?baseZoom:1.08)+')'}}/>}
    {inserts.map((item,i)=><Sequence key={i} from={Math.round(item.start*fps)}
      durationInFrames={Math.round(item.end*fps)-Math.round(item.start*fps)}>
      <Footage insert={item}/>
    </Sequence>)}
    <AbsoluteFill style={{background:'linear-gradient(180deg,rgba(7,14,31,.58),transparent 37%,transparent 51%,rgba(6,11,24,.62) 77%,rgba(5,10,20,.72))'}}/>
    <Opening {...props}/>
    <Subtitles {...props}/>
    {props.mark&&<Img src={staticFile(props.mark)} style={{position:'absolute',top:115,left:82,width:132,
      filter:'brightness(0) invert(1) drop-shadow(0 2px 6px #10182755)'}}/>}
  </AbsoluteFill>;
};
