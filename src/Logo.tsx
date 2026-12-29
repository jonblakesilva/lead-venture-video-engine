import React from 'react';
import {Img, staticFile} from 'remotion';
import {useBrand} from './brand';

/** The brand logo on a white tile, the same way the website shows it. Dark letters stay readable on dark footage. */
export const Logo: React.FC<{height: number}> = ({height}) => {
  const b = useBrand();
  if (!b.logo) return null;
  return (
    <div style={{display: 'inline-flex', alignItems: 'center', background: '#fff', borderRadius: height * 0.18, padding: `${height * 0.14}px ${height * 0.18}px`, boxShadow: `0 ${height * 0.06}px ${height * 0.25}px rgba(0,0,0,.35)`}}>
      <Img src={staticFile(b.logo)} style={{height: height * 0.72, display: 'block'}} />
    </div>
  );
};
