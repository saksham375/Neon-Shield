'use client';

import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import { Sphere, Stars, useTexture } from '@react-three/drei';
import * as THREE from 'three';

export function NeonGlobe() {
  const globeRef = useRef<THREE.Mesh>(null);
  const atmosphereRef = useRef<THREE.Mesh>(null);

  const earthTexture = useTexture('/textures/earth-night.jpg');
  const bumpTexture = useTexture('/textures/earth-bump.jpg');

  useFrame(() => {
    if (globeRef.current) {
      globeRef.current.rotation.y += 0.0004;
    }
    if (atmosphereRef.current) {
      atmosphereRef.current.rotation.y += 0.0004;
    }
  });

  const atmosphereMaterial = useMemo(() => {
    return new THREE.ShaderMaterial({
      uniforms: {
        glowColor: { value: new THREE.Color('#4A9EFF') },
        innerColor: { value: new THREE.Color('#1e3a5f') },
      },
      vertexShader: `
        varying vec3 vNormal;
        varying vec3 vPositionNormal;
        void main() {
          vNormal = normalize(normalMatrix * normal);
          vPositionNormal = normalize((modelViewMatrix * vec4(position, 1.0)).xyz);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 glowColor;
        uniform vec3 innerColor;
        varying vec3 vNormal;
        varying vec3 vPositionNormal;
        void main() {
          float fresnel = dot(vNormal, vPositionNormal);
          float outerRim = pow(1.0 - fresnel, 1.5) * 0.7;
          float innerGlow = pow(1.0 - fresnel, 3.0) * 1.4;
          vec3 color = mix(innerColor, glowColor, fresnel);
          float intensity = outerRim + innerGlow;
          gl_FragColor = vec4(color, 1.0) * intensity;
        }
      `,
      side: THREE.BackSide,
      blending: THREE.AdditiveBlending,
      transparent: true,
      depthWrite: false,
      depthTest: false,
    });
  }, []);

  return (
    <group>
      <Stars radius={100} depth={50} count={2000} factor={2.5} speed={0} />

      {/* Layer 0 — Base Globe (only depth-writer) */}
      <Sphere ref={globeRef} args={[1, 64, 64]} renderOrder={0}>
        <meshPhongMaterial
          map={bumpTexture}
          emissiveMap={earthTexture}
          emissive="#F4A261"
          emissiveIntensity={1.8}
          bumpMap={bumpTexture}
          bumpScale={0.05}
          color="#0a0f1a"
          specular="#1a2030"
          shininess={10}
          depthWrite={true}
          depthTest={true}
        />
      </Sphere>

      {/* Layer 1 — Coordinate Grid (wireframe overlay, no depth write) */}
      <Sphere args={[1.01, 32, 32]} renderOrder={1}>
        <meshBasicMaterial
          wireframe
          transparent
          opacity={0.08}
          color="#4A9EFF"
          depthWrite={false}
        />
      </Sphere>

      {/* Layer 2 — Inner Haze (soft glow, ignores depth) */}
      <Sphere args={[1.05, 64, 64]} renderOrder={2}>
        <meshBasicMaterial
          transparent
          opacity={0.06}
          color="#94A3B8"
          depthWrite={false}
          depthTest={false}
          side={THREE.BackSide}
        />
      </Sphere>

      {/* Layer 3 — Atmosphere (Fresnel rim glow, ignores depth) */}
      <Sphere ref={atmosphereRef} args={[1.15, 64, 64]} material={atmosphereMaterial} renderOrder={3} />
    </group>
  );
}
