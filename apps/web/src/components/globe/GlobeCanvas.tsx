'use client';

import React, { memo, Suspense } from 'react';
import { Canvas } from '@react-three/fiber';
import { Scene } from './Scene';

export const GlobeCanvas = memo(() => (
  <Canvas
    camera={{ position: [0, 0, 2.5], near: 0.5, far: 1000 }}
    dpr={1}
    gl={{
      antialias: true,
      powerPreference: 'high-performance',
    }}
  >
    <Suspense fallback={null}>
      <Scene />
    </Suspense>
  </Canvas>
));
GlobeCanvas.displayName = 'GlobeCanvas';
