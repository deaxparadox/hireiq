/**
 * Helper for components that can render either as a full-screen modal OR
 * embedded inside an existing page layout (controlled by the `embedInPage`
 * prop). Centralises the wrapper-class conditional that was previously
 * duplicated across ~9 modal components.
 *
 * Each component still passes its own custom classes (background colour,
 * overflow behaviour) since these vary by content. The helper just owns
 * the structural part of the conditional.
 *
 * Usage:
 *   const wrapperClass = getEmbeddableWrapperClass({
 *     embedInPage,
 *     embedExtra: 'overflow-hidden bg-[var(--color-card)]',
 *   });
 */

interface WrapperOpts {
  embedInPage?: boolean;
  /** Extra classes to append in embed-in-page mode (e.g. background colour). */
  embedExtra?: string;
  /** Extra classes to append in modal mode (rarely needed). */
  modalExtra?: string;
}

const EMBED_BASE = 'flex-1 flex flex-col min-h-0';
const MODAL_BASE = 'fixed inset-0 z-[100] flex flex-col animate-modalFadeIn';
const MODAL_DEFAULT_BG = 'bg-white';

export function getEmbeddableWrapperClass({
  embedInPage,
  embedExtra = '',
  modalExtra = '',
}: WrapperOpts): string {
  if (embedInPage) {
    return embedExtra ? `${EMBED_BASE} ${embedExtra}` : EMBED_BASE;
  }
  // If caller already specified a bg-* class in modalExtra, skip the
  // default bg-white so we don't end up with two background colours.
  const hasCustomBg = /\bbg-[\w[\]/(),.\-#]+/.test(modalExtra);
  const bg = hasCustomBg ? '' : MODAL_DEFAULT_BG;
  return [MODAL_BASE, bg, modalExtra].filter(Boolean).join(' ');
}
