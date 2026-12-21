'use client';

import { useRef, useMemo, useEffect } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

interface ParticleData {
  t: number;           // Position along curve (0-1)
  speed: number;       // Travel speed
  offset: THREE.Vector3; // Slight spread from center line
  brightness: number;  // Individual brightness variation
}

interface ParticleStreamProps {
  curve: THREE.QuadraticBezierCurve3;
  color: THREE.Color;
  volume: number;
  particleCount: number;
  opacity?: number;
}

const MAX_PARTICLES = 80;

export function ParticleStream({
  curve,
  color,
  volume,
  particleCount,
  opacity = 0.8,
}: ParticleStreamProps) {
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const particlesRef = useRef<ParticleData[]>([]);
  const dummy = useMemo(() => new THREE.Object3D(), []);

  // Initialize particles
  useEffect(() => {
    const count = Math.min(particleCount, MAX_PARTICLES);
    particlesRef.current = Array.from({ length: count }, (_, i) => ({
      t: (i / count) + Math.random() * 0.15,
      speed: 0.25 + (volume / 100000) * 0.75,
      offset: new THREE.Vector3(
        (Math.random() - 0.5) * 0.003,
        (Math.random() - 0.5) * 0.003,
        (Math.random() - 0.5) * 0.003,
      ),
      brightness: 0.6 + Math.random() * 0.4,
    }));
  }, [particleCount, volume]);

  useFrame((_, delta) => {
    if (!meshRef.current) return;

    particlesRef.current.forEach((p, i) => {
      // Advance particle along curve
      p.t += p.speed * delta;
      if (p.t > 1) {
        p.t -= 1;
        p.brightness = 0.6 + Math.random() * 0.4;
      }

      // Get position on curve
      const point = curve.getPoint(p.t);

      // Add slight offset for organic look
      point.add(p.offset);

      // Scale particles smaller near source, larger near target
      const scale = 0.6 + p.t * 0.8;

      dummy.position.copy(point);
      dummy.scale.setScalar(scale);
      dummy.updateMatrix();

      meshRef.current!.setMatrixAt(i, dummy.matrix);
    });

    meshRef.current!.instanceMatrix.needsUpdate = true;
  });

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (meshRef.current) {
        meshRef.current.dispose();
      }
    };
  }, []);

  const count = Math.min(particleCount, MAX_PARTICLES);

  return (
    <instancedMesh
      ref={meshRef}
      args={[undefined, undefined, count]}
      frustumCulled={false}
    >
      <sphereGeometry args={[0.004, 6, 6]} />
      <meshBasicMaterial
        color={color}
        transparent
        opacity={opacity}
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </instancedMesh>
  );
}

// Hook to calculate optimal particle count based on volume
export function useParticleCount(volume: number): number {
  return useMemo(() => {
    // More volume = more particles
    if (volume > 50000) return 60;
    if (volume > 30000) return 45;
    if (volume > 10000) return 30;
    return 15;
  }, [volume]);
}
