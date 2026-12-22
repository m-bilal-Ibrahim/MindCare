// ============================================================
// MindCare — Heading words rise into view from behind a mask, one after another
// Wrap a heading's content: <h2><RiseText>Not an app. <br /><em>…</em></RiseText></h2>
// Keeps <em>, <br> and other inline elements; only plain text is split into words.
// ============================================================

import React, { Children, cloneElement, isValidElement, type ReactElement, type ReactNode } from 'react';
import { motion, type Variants } from 'framer-motion';

const word: Variants = {
  hidden: { y: '115%', rotate: 6 },
  visible: { y: '0%', rotate: 0, transition: { duration: 0.8, ease: [0.22, 1, 0.36, 1] } },
};

function split(node: ReactNode): ReactNode {
  if (typeof node === 'string') {
    return node.split(/(\s+)/).map((part, i) =>
      !part || /^\s+$/.test(part) ? (
        part
      ) : (
        // Padding + negative margin keep descenders and italic tails from being clipped.
        <span key={i} className="inline-block overflow-hidden align-bottom px-[0.06em] -mx-[0.06em] pb-[0.1em] -mb-[0.1em]">
          <motion.span className="inline-block origin-bottom-left" variants={word}>
            {part}
          </motion.span>
        </span>
      )
    );
  }
  if (isValidElement(node) && node.type !== 'br') {
    const el = node as ReactElement<{ children?: ReactNode }>;
    return cloneElement(el, undefined, ...Children.toArray(el.props.children).map(split));
  }
  return node;
}

const RiseText: React.FC<{ children: ReactNode; stagger?: number }> = ({ children, stagger = 0.06 }) => (
  <motion.span
    initial="hidden"
    whileInView="visible"
    viewport={{ once: true, amount: 0.6 }}
    variants={{ hidden: {}, visible: { transition: { staggerChildren: stagger } } }}
  >
    {Children.toArray(children).map(split)}
  </motion.span>
);

export default RiseText;
