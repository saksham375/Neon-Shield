'use client';

import { memo, useState, useEffect } from 'react';
import { useAttackStore, Incident } from '@/store/useAttackStore';
import { AlertTriangle, Clock, CheckCircle, ChevronDown, MessageSquare, Trash2 } from 'lucide-react';

const SEVERITY_CLASSES: Record<string, string> = {
  CRITICAL: 'bg-red-500/15 text-red-400 border border-red-500/25',
  HIGH: 'bg-amber-500/15 text-amber-400 border border-amber-500/25',
  MEDIUM: 'bg-blue-500/15 text-blue-400 border border-blue-500/25',
  LOW: 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/25',
};

const STATUS_CLASSES: Record<string, string> = {
  OPEN: 'bg-amber-500/15 text-amber-400 border border-amber-500/25',
  INVESTIGATING: 'bg-blue-500/15 text-blue-400 border border-blue-500/25',
  MITIGATED: 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/25',
  RESOLVED: 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/25',
};

const STATUS_OPTIONS = ['OPEN', 'INVESTIGATING', 'MITIGATED', 'RESOLVED'];

export const IncidentPanel = memo(function IncidentPanel() {
  const incidents = useAttackStore((s) => s.incidents);
  const addIncident = useAttackStore((s) => s.addIncident);
  const updateIncident = useAttackStore((s) => s.updateIncident);
  const removeIncident = useAttackStore((s) => s.removeIncident);

  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [commentText, setCommentText] = useState('');
  const [commentLoading, setCommentLoading] = useState(false);

  useEffect(() => {
    fetch('/api/incidents')
      .then((r) => r.json())
      .then((data) => {
        if (data.incidents) {
          data.incidents.forEach((inc: Incident) => addIncident(inc));
        }
      })
      .catch(console.error);
  }, []);

  const handleAddComment = async (incidentId: string) => {
    if (!commentText.trim()) return;
    setCommentLoading(true);

    try {
      const res = await fetch(
        `/api/incidents/${incidentId}/events?actor=analyst&action=comment&detail=${encodeURIComponent(commentText)}`,
        { method: 'POST' }
      );
      const updated = await res.json();
      updateIncident(incidentId, updated);
      setCommentText('');
    } catch (err) {
      console.error('Failed to add comment:', err);
    } finally {
      setCommentLoading(false);
    }
  };

  const handleStatusChange = async (incidentId: string, newStatus: string) => {
    try {
      const res = await fetch(`/api/incidents/${incidentId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus, actor: 'analyst' }),
      });
      const updated = await res.json();
      updateIncident(incidentId, updated);
    } catch (err) {
      console.error('Failed to update status:', err);
    }
  };

  const handleDelete = async (incidentId: string) => {
    try {
      await fetch(`/api/incidents/${incidentId}`, { method: 'DELETE' });
      removeIncident(incidentId);
      if (expandedId === incidentId) setExpandedId(null);
    } catch (err) {
      console.error('Failed to delete incident:', err);
    }
  };

  const formatTime = (iso: string) => {
    try {
      return new Date(iso).toLocaleTimeString('en-US', {
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      });
    } catch {
      return iso;
    }
  };

  if (incidents.length === 0) {
    return (
      <div className="p-4 text-center">
        <div className="text-[11px] text-text-dim">No incidents yet</div>
        <div className="text-[10px] text-text-dim mt-1">
          Use &quot;Create Incident&quot; in Mitigation Controls to start tracking
        </div>
      </div>
    );
  }

  return (
    <div className="p-4 space-y-3 max-h-[400px] overflow-y-auto">
      {incidents.map((incident) => {
        const isExpanded = expandedId === incident.id;
        const latestEvent = incident.timeline[incident.timeline.length - 1];

        return (
          <div
            key={incident.id}
            className="rounded-xl border border-white/[0.08] bg-white/[0.02] overflow-hidden"
          >
            {/* Header — always visible */}
            <div
              className="flex items-start justify-between px-3 py-2.5 cursor-pointer hover:bg-white/[0.02] transition-colors"
              onClick={() => setExpandedId(isExpanded ? null : incident.id)}
            >
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-[10px] font-mono text-text-dim">{incident.id}</span>
                  <span className={`px-1.5 py-0.5 rounded text-[9px] font-semibold ${SEVERITY_CLASSES[incident.severity]}`}>
                    {incident.severity}
                  </span>
                  <span className={`px-1.5 py-0.5 rounded text-[9px] font-semibold ${STATUS_CLASSES[incident.status]}`}>
                    {incident.status}
                  </span>
                </div>
                <div className="text-[11px] font-semibold text-text-primary truncate">
                  {incident.title}
                </div>
                {latestEvent && (
                  <div className="text-[9px] text-text-dim mt-0.5 truncate">
                    {formatTime(latestEvent.timestamp)} — {latestEvent.detail}
                  </div>
                )}
              </div>
              <ChevronDown
                size={12}
                className={`text-text-dim shrink-0 ml-2 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
              />
            </div>

            {/* Expanded detail */}
            {isExpanded && (
              <div className="px-3 pb-3 border-t border-white/[0.06]">
                {/* Status controls */}
                <div className="flex items-center gap-2 mt-2 mb-3">
                  <span className="text-[9px] text-text-dim">Status:</span>
                  <div className="flex gap-1">
                    {STATUS_OPTIONS.map((s) => (
                      <button
                        key={s}
                        onClick={() => handleStatusChange(incident.id, s)}
                        className={`px-1.5 py-0.5 rounded text-[8px] font-semibold transition-all ${
                          incident.status === s
                            ? STATUS_CLASSES[s]
                            : 'text-text-dim hover:text-text-primary hover:bg-white/5'
                        }`}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Metadata */}
                <div className="grid grid-cols-2 gap-1 mb-3 text-[9px]">
                  <div className="text-text-dim">
                    Attacks: <span className="text-text-primary">{incident.attack_ids.length}</span>
                  </div>
                  <div className="text-text-dim">
                    Peak: <span className="text-text-primary">{incident.volume_peak.toLocaleString()} RPS</span>
                  </div>
                  <div className="text-text-dim">
                    Sources: <span className="text-text-primary">{incident.source_countries.join(', ') || '—'}</span>
                  </div>
                  <div className="text-text-dim">
                    Types: <span className="text-text-primary">{incident.attack_types.join(', ') || '—'}</span>
                  </div>
                </div>

                {/* Timeline */}
                <div className="space-y-1.5 mb-3">
                  <div className="text-[9px] font-semibold text-text-dim uppercase tracking-wider">Timeline</div>
                  <div className="max-h-[120px] overflow-y-auto space-y-1">
                    {incident.timeline.map((event, idx) => (
                      <div key={idx} className="flex items-start gap-2 text-[9px]">
                        <span className="text-text-dim font-mono shrink-0 w-10">
                          {formatTime(event.timestamp)}
                        </span>
                        <span className="text-accent shrink-0">{event.actor}</span>
                        <span className="text-text-dim">{event.detail}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Add comment */}
                <div className="flex gap-1.5">
                  <input
                    type="text"
                    value={commentText}
                    onChange={(e) => setCommentText(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleAddComment(incident.id)}
                    placeholder="Add comment..."
                    className="flex-1 px-2 py-1 rounded-lg bg-white/5 border border-white/10 text-[10px] text-text-primary placeholder:text-text-dim focus:outline-none focus:border-accent/30"
                  />
                  <button
                    onClick={() => handleAddComment(incident.id)}
                    disabled={commentLoading || !commentText.trim()}
                    className="px-2 py-1 rounded-lg bg-accent/10 text-accent text-[10px] font-semibold hover:bg-accent/20 transition-colors disabled:opacity-50"
                  >
                    <MessageSquare size={10} />
                  </button>
                  <button
                    onClick={() => handleDelete(incident.id)}
                    className="px-2 py-1 rounded-lg bg-red-500/10 text-red-400 text-[10px] font-semibold hover:bg-red-500/20 transition-colors"
                  >
                    <Trash2 size={10} />
                  </button>
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
});
