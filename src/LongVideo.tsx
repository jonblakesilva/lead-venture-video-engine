import React from 'react';
import {AbsoluteFill,OffthreadVideo,staticFile,Sequence,useVideoConfig,Audio} from 'remotion';
import {Captions,Word} from './Captions';
export type LongProps={video:string;durationSeconds:number;words:Word[];brand:{name:string;background:string;foreground:string;accent:string};chapters:{start:number;title:string}[];overlays:{start:number;end:number;title:string;body:string;image?:string}[];music:string;musicVolume:number;captions:boolean};
export const longDefaults:LongProps={video:'',durationSeconds:12,words:[],brand:{name:'Lead Venture',background:'#101827',foreground:'#fff',accent:'#35e0b0'},chapters:[{start:0,title:'Introduction'}],overlays:[{start:2,end:6,title:'Key takeaway',body:'Make every video count.'}],music:'',musicVolume:.08,captions:false};
export const LongVideo:React.FC<LongProps>=({video,words,brand,chapters,overlays,music,musicVolume,captions})=>{const {fps}=useVideoConfig();return <AbsoluteFill style={{background:brand.background,color:brand.foreground,fontFamily:'Arial'}}>
{video&&<OffthreadVideo src={staticFile(video)} style={{width:'100%',height:'100%',objectFit:'contain'}}/>}
{music&&<Audio src={staticFile(music)} volume={Math.max(0,Math.min(1,musicVolume))} loop/>}
<div style={{position:'absolute',top:'5%',left:'5%',fontSize:36,color:brand.accent,fontWeight:800}}>{brand.name}</div>
{chapters.map((c,i)=><Sequence key={i} from={Math.round(c.start*fps)} durationInFrames={fps*3}><div style={{position:'absolute',left:'5%',bottom:'12%',background:brand.background,padding:24,borderLeft:'8px solid '+brand.accent,fontSize:48,fontWeight:800}}>{c.title}</div></Sequence>)}
{overlays.map((o,i)=><Sequence key={i} from={Math.round(o.start*fps)} durationInFrames={Math.max(1,Math.round((o.end-o.start)*fps))}><div style={{position:'absolute',right:'5%',top:'20%',width:'36%',background:brand.background,padding:32,borderRadius:24}}>{o.image&&<img src={staticFile(o.image)} style={{width:'100%',maxHeight:350,objectFit:'contain'}}/>}<div style={{fontSize:48,color:brand.accent,fontWeight:800}}>{o.title}</div><div style={{fontSize:34,marginTop:16}}>{o.body}</div></div></Sequence>)}
{captions&&<Captions words={words} accent={brand.accent}/>}</AbsoluteFill>};
