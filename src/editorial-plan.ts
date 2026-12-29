import type {EditorialProps} from './Editorial';

export function validate(p:EditorialProps){
  let end=0;
  if(!(Number.isFinite(p.durationSeconds)&&p.durationSeconds>=1/30&&p.titleEnd>0&&p.titleEnd<=p.durationSeconds)){
    throw Error('Invalid program or title duration');
  }
  for(const item of p.inserts){
    if(!item.video?.trim()||item.approved!==true||!item.license?.trim()||!item.source?.trim()||
       !(item.start>=end&&item.end<=p.durationSeconds&&item.end-item.start>=.1&&
         (item.offset??0)>=0&&(item.zoom??1)>=1&&(item.zoom??1)<=1.4)){
      throw Error('Review insert timing, source and license');
    }
    end=item.end;
  }
  if(p.words.some((word,i)=>!word.text.trim()||
    !(word.start>=(p.words[i-1]?.start??0)&&word.end>word.start&&word.end<=p.durationSeconds))){
    throw Error('Invalid caption timing or text');
  }
  if(p.breaks.some((n,i)=>!Number.isInteger(n)||n<1||n>=p.words.length||n<=(p.breaks[i-1]??0))){
    throw Error('Caption breaks must be increasing word indices');
  }
}
