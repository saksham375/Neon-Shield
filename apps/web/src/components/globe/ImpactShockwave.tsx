'use client';

import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

interface ShockwaveData {
  ring: THREE.Mesh;
  ring2: THREE.Mesh;
  ring3: THREE.Mesh;
  light: THREE.PointLight;
  startTime: number;
  duration: number;
  maxRadius: number;
}

interface ImpactShockwaveProps {
  position: THREE.Vector3;
  quaternion: THREE.Quaternion;
  color: THREE.Color;
  volume: number;
  startTime: number;
  dimFactor?: number;
}

// Shockwave ring shader for more dramatic effect
const shockwaveVertexShader = `
  varying vec2 vUv;

  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const shockwaveFragmentShader = `
  uniform vec3 uColor;
  uniform float uOpacity;
  uniform float uTime;

  varying vec2 vUv;

  void main() {
    // Distance from center of ring
    float dist = length(vUv - 0.5) * 2.0;

    // Ring effect: bright edge, transparent center
    float ring = smoothstep(0.8, 1.0, dist) * smoothstep(1.0, 0.9, dist);

    // Outer glow
    float glow = exp(-dist * 3.0) * 0.3;

    float alpha = (ring + glow) * uOpacity;

    gl_FragColor = vec4(uColor, alpha);
  }
`;

export function ImpactShockwave({
  position,
  quaternion,
  color,
  volume,
  startTime,
  dimFactor = 1.0,
}: ImpactShockwaveProps) {
  const ringsRef = useRef<ShockwaveData[]>([]);

  // Create rings on mount
  useMemo(() => {
    const baseRadius = 0.01 + (volume / 100000) * 0.04;
    const duration = 2.0;

    // Create 3 rings with staggered timing
    const rings: ShockwaveData[] = [];
    for (let i = 0; i < 3; i++) {
      const ringMat = new THREE.MeshBasicMaterial({
        color: color,
        transparent: true,
        opacity: 0.6,
        side: THREE.DoubleSide,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      });

      const ring = new THREE.Mesh(
        new THREE.RingGeometry(baseRadius * 0.8, baseRadius * 1.2, 64),
        ringMat
      );
      ring.position.copy(position);
      ring.quaternion.copy(quaternion);
      ring.visible = false;

      // Secondary ring (slightly larger, dimmer)
      const ring2Mat = new THREE.MeshBasicMaterial({
        color: color,
        transparent: true,
        opacity: 0.3,
        side: THREE.DoubleSide,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      });

      const ring2 = new THREE.Mesh(
        new THREE.RingGeometry(baseRadius * 1.5, baseRadius * 1.8, 64),
        ring2Mat
      );
      ring2.position.copy(position);
      ring2.quaternion.copy(quaternion);
      ring2.visible = false;

      // Third ring (largest, faintest)
      const ring3Mat = new THREE.MeshBasicMaterial({
        color: color,
        transparent: true,
        opacity: 0.15,
        side: THREE.DoubleSide,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      });

      const ring3 = new THREE.Mesh(
        new THREE.RingGeometry(baseRadius * 2.5, baseRadius * 2.8, 64),
        ring3Mat
      );
      ring3.position.copy(position);
      ring3.quaternion.copy(quaternion);
      ring3.visible = false;

      // Impact light
      const light = new THREE.PointLight(color, 0, 0.3);
      light.position.copy(position);

      rings.push({
        ring,
        ring2,
        ring3,
        light,
        startTime: startTime + i * 0.15,
        duration,
        maxRadius: baseRadius * 4,
      });
    }

    ringsRef.current = rings;
  }, [position, quaternion, color, volume, startTime]);

  // Animation is handled by parent Scene component
  // This component just provides the ring meshes

  return null; // Rings are added to scene by parent
}

// Helper to get ring meshes for manual animation
export function getShockwaveMeshes(rings: ShockwaveData[]): THREE.Mesh[] {
  return rings.flatMap(r => [r.ring, r.ring2, r.ring3]);
}

// Animation function for shockwaves (call in useFrame)
export function animateShockwaves(
  rings: ShockwaveData[],
  currentTime: number,
  dimFactor: number = 1.0
): void {
  rings.forEach((r) => {
    const age = currentTime - r.startTime;
    if (age < 0) return;

    const progress = age / r.duration;
    if (progress > 1) {
      r.ring.visible = false;
      r.ring2.visible = false;
      r.ring3.visible = false;
      r.light.intensity = 0;
      return;
    }

    // Animate primary ring
    r.ring.visible = true;
    const scale1 = 1 + progress * 8;
    r.ring.scale.setScalar(scale1);
    const opacity1 = Math.max(0, 0.6 * Math.exp(-progress * 3)) * dimFactor;
    (r.ring.material as THREE.MeshBasicMaterial).opacity = opacity1;

    // Animate secondary ring (delayed)
    if (progress > 0.1) {
      r.ring2.visible = true;
      const subProgress = (progress - 0.1) / 0.9;
      const scale2 = 1 + subProgress * 6;
      r.ring2.scale.setScalar(scale2);
      const opacity2 = Math.max(0, 0.3 * Math.exp(-subProgress * 3)) * dimFactor;
      (r.ring2.material as THREE.MeshBasicMaterial).opacity = opacity2;
    }

    // Animate third ring (more delayed)
    if (progress > 0.2) {
      r.ring3.visible = true;
      const subProgress = (progress - 0.2) / 0.8;
      const scale3 = 1 + subProgress * 5;
      r.ring3.scale.setScalar(scale3);
      const opacity3 = Math.max(0, 0.15 * Math.exp(-subProgress * 4)) * dimFactor;
      (r.ring3.material as THREE.MeshBasicMaterial).opacity = opacity3;
    }

    // Impact flash
    if (progress < 0.1) {
      r.light.intensity = 2 * (1 - progress * 10) * dimFactor;
    } else {
      r.light.intensity = 0;
    }
  });
}
