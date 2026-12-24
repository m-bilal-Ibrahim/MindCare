// ============================================================
// MindCare — "See it in action" Video Section
// A silent loop of a therapy session plays as a preview. Play starts it from the
// beginning with controls and music, the cover fading away. When it ends or is
// scrolled off the screen, it goes back to the silent preview.
// Clip: Mixkit #32066 "Woman talking with her psychologist" (free 720p download).
// Music: original piece composed for this clip (no third-party audio).
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { Play } from 'lucide-react';
import Reveal from '../motion/Reveal';
import RiseText from '../motion/RiseText';

interface VideoSectionProps {
  videoUrl?: string;
}

const VideoSection: React.FC<VideoSectionProps> = ({ videoUrl = '/therapy-session.mp4' }) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);

  const start = () => {
    const v = videoRef.current;
    if (!v) return;
    v.currentTime = 0;
    v.loop = false;
    v.muted = false; // only the preview loop is silent
    v.controls = true;
    v.play().catch(() => {});
    setPlaying(true);
  };

  const backToPreview = () => {
    const v = videoRef.current;
    if (!v) return;
    v.muted = true;
    v.loop = true;
    v.controls = false;
    v.play().catch(() => {});
    setPlaying(false);
  };

  // No music from a video the visitor can no longer see.
  useEffect(() => {
    if (!playing || !videoRef.current) return;
    const seen = new IntersectionObserver(([e]) => e.intersectionRatio < 0.25 && backToPreview(), { threshold: 0.25 });
    seen.observe(videoRef.current);
    return () => seen.disconnect();
  }, [playing]);

  return (
    <section id="watch" className="py-24 scroll-mt-20" aria-labelledby="watch-heading">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8">
        <Reveal>
          <p className="text-xs font-semibold tracking-[0.2em] text-gray-500 uppercase mb-4 text-center">
            See it in action
          </p>
          <h2
            id="watch-heading"
            className="text-4xl sm:text-5xl font-black text-gray-900 leading-tight text-center mb-12"
          ><RiseText>
            14 seconds,{' '}
            <em style={{ fontFamily: "'Playfair Display', serif" }}>one honest look.</em>
          </RiseText></h2>
        </Reveal>

        <motion.div
          initial={{ opacity: 0, y: 60, scale: 0.92, }}
          whileInView={{ opacity: 1, y: 0, scale: 1, }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 1, ease: [0.16, 1, 0.3, 1] }}
          className="relative"
        >
          {/* Warm halo */}
          <div className="absolute -inset-4 rounded-[2.5rem] bg-gradient-to-br from-orange-300/40 via-rose-300/30 to-purple-300/30 blur-3xl" aria-hidden="true" />

          <div className="relative aspect-video rounded-3xl overflow-hidden shadow-2xl shadow-gray-900/25 ring-1 ring-black/5 bg-gray-900">
            <video
              ref={videoRef}
              src={videoUrl}
              autoPlay
              muted
              loop
              playsInline
              preload="metadata"
              aria-label="A woman talking with her psychologist in a therapy session"
              className="absolute inset-0 w-full h-full object-cover"
              onEnded={backToPreview}
            />

            <AnimatePresence>
              {!playing && (
                <motion.button
                  key="cover"
                  type="button"
                  onClick={start}
                  aria-label="Play the therapy session video"
                  className="group absolute inset-0 flex items-center justify-center"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0, scale: 1.04, transition: { duration: 0.5, ease: 'easeOut' } }}
                >
                  <span className="absolute inset-0 bg-gradient-to-t from-gray-900/70 via-gray-900/25 to-gray-900/10 transition-opacity duration-500 group-hover:opacity-70" />
                  {/* Play button with soft pulsing rings */}
                  <span className="relative flex items-center justify-center">
                    <span className="absolute w-20 h-20 rounded-full bg-white/30 animate-ping" />
                    <span className="absolute w-28 h-28 rounded-full border border-white/30" />
                    <motion.span
                      className="relative w-20 h-20 rounded-full bg-white shadow-2xl flex items-center justify-center"
                      whileHover={{ scale: 1.12 }}
                      whileTap={{ scale: 0.95 }}
                      transition={{ type: 'spring', stiffness: 350, damping: 15 }}
                    >
                      <Play size={28} className="text-gray-900 ml-1" fill="currentColor" aria-hidden="true" />
                    </motion.span>
                  </span>
                </motion.button>
              )}
            </AnimatePresence>
          </div>
        </motion.div>
      </div>
    </section>
  );
};

export default VideoSection;
