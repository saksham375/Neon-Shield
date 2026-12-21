'use client';

import { useRef, useMemo, useEffect, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

interface AttackArcProps {
  id: string;
  source: { lat: number; lng: number };
  target: { lat: number; lng: number };
  type: 'udp_flood' | 'syn_flood' | 'http_flood' | 'unknown';
  confidence: number;
  volume: number;
  onExpire?: (id: string) => void;
  selected?: boolean;
  dimmed?: boolean;
}

function latLngToVector3(lat: number, lng: number, radius: number = 1): THREE.Vector3 {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lng + 180) * (Math.PI / 180);
  return new THREE.Vector3(
    -(radius * Math.sin(phi) * Math.cos(theta)),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta)
  );
}

const ATTACK_COLORS: Record<string, THREE.Color> = {
  udp_flood: new THREE.Color('#F4A261'),
  syn_flood: new THREE.Color('#E6864A'),
  http_flood: new THREE.Color('#E63946'),
  unknown: new THREE.Color('#4A9EFF'),
};

const ATTACK_HEX: Record<string, string> = {
  udp_flood: '#F4A261',
  syn_flood: '#E6864A',
  http_flood: '#E63946',
  unknown: '#4A9EFF',
};

export function AttackArc({
  id, source, target, type, confidence, volume,
  onExpire, selected, dimmed,
}: AttackArcProps) {
  const lineRef = useRef<THREE.Line>(null);
  const particleRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const ring2Ref = useRef<THREE.Mesh>(null);
  const sourceDotRef = useRef<THREE.Mesh>(null);
  const targetDotRef = useRef<THREE.Mesh>(null);
  const life = useRef(0);
  const [isAlive, setIsAlive] = useState(true);

  const LIFETIME = 3.0;
  const FADE_IN_END = 0.1;
  const PARTICLE_START = 0.1;
  const PARTICLE_END = 1.1;
  const IMPACT_TIME = 1.1;
  const FADE_OUT_START = 2.0;

  const { curve, color, sourceVec, targetVec, vertexColors, targetQuaternion } = useMemo(() => {
    const sourceRadius = 1 + Math.random() * 0.002;
    const targetRadius = 1 + Math.random() * 0.002;
    const sourceVec = latLngToVector3(source.lat, source.lng, sourceRadius);
    const targetVec = latLngToVector3(target.lat, target.lng, targetRadius);

    const mid = new THREE.Vector3().addVectors(sourceVec, targetVec).multiplyScalar(0.5);
    const distance = sourceVec.distanceTo(targetVec);
    const elevation = 1 + 0.2 + (distance * 0.6);
    mid.normalize().multiplyScalar(elevation);

    const curve = new THREE.QuadraticBezierCurve3(sourceVec, mid, targetVec);
    const points = curve.getPoints(50);
    const color = ATTACK_COLORS[type] || ATTACK_COLORS.unknown;

    // Tapered beam: opacity gradient from 0.2 (source) to 1.0 (target)
    const positions = new Float32Array(points.length * 3);
    const colors = new Float32Array(points.length * 3);
    points.forEach((p, i) => {
      positions[i * 3] = p.x;
      positions[i * 3 + 1] = p.y;
      positions[i * 3 + 2] = p.z;
      const t = i / (points.length - 1);
      const opacity = 0.2 + t * 0.8;
      colors[i * 3] = color.r * opacity;
      colors[i * 3 + 1] = color.g * opacity;
      colors[i * 3 + 2] = color.b * opacity;
    });

    // Quaternion to align ring to surface normal
    const normal = targetVec.clone().normalize();
    const targetQuaternion = new THREE.Quaternion();
    targetQuaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), normal);

    return { curve, color, sourceVec, targetVec, vertexColors: { positions, colors }, targetQuaternion };
  }, [source, target, type]);

  useFrame((state, delta) => {
    if (!isAlive) return;

    life.current += delta;

    let opacity = confidence;
    if (life.current < FADE_IN_END) {
      opacity = (life.current / FADE_IN_END) * confidence;
    } else if (life.current < FADE_OUT_START) {
      const pulse = Math.sin(state.clock.elapsedTime * 8) * 0.15 + 0.85;
      opacity = confidence * pulse;
    } else if (life.current < LIFETIME) {
      opacity = confidence * (1 - (life.current - FADE_OUT_START) / (LIFETIME - FADE_OUT_START));
    } else {
      setIsAlive(false);
      return;
    }

    // Dim factor for non-selected arcs
    const dimFactor = dimmed ? 0.15 : 1.0;
    const effectiveOpacity = opacity * dimFactor;

    if (lineRef.current) {
      const material = lineRef.current.material as THREE.LineBasicMaterial;
      material.opacity = THREE.MathUtils.lerp(material.opacity, effectiveOpacity, 0.1);
    }

    if (sourceDotRef.current) {
      const material = sourceDotRef.current.material as THREE.MeshBasicMaterial;
      material.opacity = THREE.MathUtils.lerp(material.opacity, effectiveOpacity * 0.8, 0.1);
    }

    if (targetDotRef.current) {
      const material = targetDotRef.current.material as THREE.MeshBasicMaterial;
      material.opacity = THREE.MathUtils.lerp(material.opacity, effectiveOpacity * 0.9, 0.1);
    }

    if (particleRef.current) {
      if (life.current > PARTICLE_START && life.current < PARTICLE_END) {
        const t = (life.current - PARTICLE_START) / (PARTICLE_END - PARTICLE_START);
        const point = curve.getPoint(t);
        particleRef.current.position.copy(point);
        particleRef.current.visible = true;
        const particleMaterial = particleRef.current.material as THREE.MeshBasicMaterial;
        particleMaterial.opacity = Math.min(1, t * 3) * dimFactor;
      } else {
        particleRef.current.visible = false;
      }
    }

    if (ringRef.current) {
      if (life.current > IMPACT_TIME) {
        const ringAge = life.current - IMPACT_TIME;
        ringRef.current.visible = true;
        ringRef.current.quaternion.copy(targetQuaternion);
        ringRef.current.scale.setScalar(1 + ringAge * 3);
        const ringMaterial = ringRef.current.material as THREE.MeshBasicMaterial;
        ringMaterial.opacity = Math.max(0, 0.6 - ringAge * 0.3) * dimFactor;
      } else {
        ringRef.current.visible = false;
      }
    }

    if (ring2Ref.current) {
      if (life.current > IMPACT_TIME) {
        const ringAge = life.current - IMPACT_TIME;
        ring2Ref.current.visible = true;
        ring2Ref.current.quaternion.copy(targetQuaternion);
        ring2Ref.current.scale.setScalar(1 + ringAge * 2);
        const ring2Material = ring2Ref.current.material as THREE.MeshBasicMaterial;
        ring2Material.opacity = Math.max(0, 0.2 - ringAge * 0.1) * dimFactor;
      } else {
        ring2Ref.current.visible = false;
      }
    }
  });

  useEffect(() => {
    if (!isAlive && onExpire) onExpire(id);
  }, [isAlive, onExpire, id]);

  if (!isAlive) return null;

  const hex = ATTACK_HEX[type] || '#4A9EFF';

  return (
    <group>
      {/* Tapered arc line with vertex colors */}
      <line ref={lineRef as any}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            count={vertexColors.positions.length / 3}
            array={vertexColors.positions}
            itemSize={3}
          />
          <bufferAttribute
            attach="attributes-color"
            count={vertexColors.colors.length / 3}
            array={vertexColors.colors}
            itemSize={3}
          />
        </bufferGeometry>
        <lineBasicMaterial vertexColors transparent opacity={confidence} />
      </line>

      {/* Source dot */}
      <mesh ref={sourceDotRef} position={sourceVec}>
        <sphereGeometry args={[0.006, 10, 10]} />
        <meshBasicMaterial color="#4A9EFF" transparent opacity={0.7} />
      </mesh>

      {/* Target dot */}
      <mesh ref={targetDotRef} position={targetVec}>
        <sphereGeometry args={[0.01, 10, 10]} />
        <meshBasicMaterial color={hex} transparent opacity={0.8} />
      </mesh>

      {/* Traveling particle */}
      <mesh ref={particleRef} position={sourceVec} visible={false}>
        <sphereGeometry args={[0.008, 10, 10]} />
        <meshBasicMaterial color="#4A9EFF" transparent opacity={1} />
        <pointLight intensity={1.2} distance={0.12} color={hex} />
      </mesh>

      {/* Impact ring */}
      <mesh ref={ringRef} position={targetVec} visible={false}>
        <ringGeometry args={[0.012, 0.016, 32]} />
        <meshBasicMaterial color={hex} transparent opacity={0.5} side={THREE.DoubleSide} />
      </mesh>

      {/* Secondary ring */}
      <mesh ref={ring2Ref} position={targetVec} visible={false}>
        <ringGeometry args={[0.02, 0.024, 32]} />
        <meshBasicMaterial color={hex} transparent opacity={0.15} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
}
