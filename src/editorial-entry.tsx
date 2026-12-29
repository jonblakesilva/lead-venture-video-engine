import {validate} from './editorial-plan';
import React from 'react';
import {Composition,registerRoot} from 'remotion';
import {Editorial,EditorialProps} from './Editorial';

const defaults:EditorialProps={
  video:'spot/speaker.mp4',durationSeconds:12,title:['Your','question?'],titleEnd:3,
  accent:'#FB923C',words:[],breaks:[],inserts:[],
};
registerRoot(()=><Composition id="Editorial" component={Editorial} width={1080} height={1920}
  durationInFrames={360} fps={30} defaultProps={defaults} calculateMetadata={({props})=>{
    validate(props);
    return {durationInFrames:Math.round(props.durationSeconds*30)};
  }}/>);
