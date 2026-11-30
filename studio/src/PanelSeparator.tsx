import {useRef} from 'react';

import {
  MIN_WIDTH,
  MAX_WIDTH,
  width,
  type Side
} from './ideLayout';

type Props={
  side:Side;
  value:number;
  visible:boolean;
  onResize:(value:number)=>void;
};

export function PanelSeparator({
  side,value,visible,onResize
}:Props){

  const drag=useRef<{
    pointer:number;
    x:number;
    value:number;
  }|null>(null);

  const direction=side==='left'?1:-1;

  if(!visible)
    return <div className={`panel-separator ${side} inactive`}/>;

  return <div
    className={`panel-separator ${side}`}
    role="separator"
    tabIndex={0}
    aria-orientation="vertical"
    aria-label={
      side==='left'
        ? 'Resize explorer'
        : 'Resize inspector'
    }
    aria-valuemin={MIN_WIDTH}
    aria-valuemax={MAX_WIDTH}
    aria-valuenow={value}

    onPointerDown={event=>{

      if(event.button!==0)return;

      event.preventDefault();

      drag.current={
        pointer:event.pointerId,
        x:event.clientX,
        value
      };

      event.currentTarget.setPointerCapture(
        event.pointerId
      );
    }}

    onPointerMove={event=>{

      const start=drag.current;

      if(!start||start.pointer!==event.pointerId)
        return;

      onResize(width(
        start.value+
        direction*(event.clientX-start.x)
      ));
    }}

    onPointerUp={()=>{
      drag.current=null;
    }}

    onPointerCancel={()=>{
      drag.current=null;
    }}

    onLostPointerCapture={()=>{
      drag.current=null;
    }}

    onKeyDown={event=>{

      let next=value;

      if(event.key==='ArrowRight')
        next+=direction*16;

      else if(event.key==='ArrowLeft')
        next-=direction*16;

      else if(event.key==='Home')
        next=MIN_WIDTH;

      else if(event.key==='End')
        next=MAX_WIDTH;

      else return;

      event.preventDefault();

      onResize(width(next));
    }}
  />;
}
