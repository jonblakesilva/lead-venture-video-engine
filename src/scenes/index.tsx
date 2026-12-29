import React from 'react';
import data from '../catalog.json';
import {BrandContext, resolveBrand, useBrand} from '../brand';
import * as sales from './sales';
import * as software from './software';
import * as education from './education';
import * as speaker from './speaker';
import * as conversion from './conversion';
import * as overlays from './overlays';
import {SceneComponent, SceneData, SceneEntry} from './types';

export type {SceneData} from './types';
/** Old prop name kept for existing plans. */
export type SceneProps = SceneData;

const components: Record<string, SceneComponent> = {
  'revenue-counter': sales.RevenueCounter, 'lead-funnel': sales.LeadFunnel, 'roi-calculator': sales.RoiCalculator, 'before-and-after': sales.BeforeAfter,
  'pricing-comparison': sales.PricingComparison, 'case-study': sales.CaseStudy, 'review-popup': sales.ReviewPopup, 'offer-reveal': sales.OfferReveal,
  'browser-mockup': software.BrowserMockup, 'crm-dashboard': software.CrmDashboard, 'ai-chat': software.AiChat, 'workflow-diagram': software.WorkflowDiagram,
  'website-showcase': software.WebsiteShowcase, 'typing-animation': software.TypingAnimation, 'code-reveal': software.CodeReveal, notification: software.Notification,
  'numbered-list': education.NumberedList, 'bar-chart': education.BarChart, 'step-guide': education.StepGuide, 'comparison-table': education.ComparisonTable,
  'myth-vs-fact': education.MythVsFact, whiteboard: education.Whiteboard, quote: education.Quote, checklist: education.Checklist,
  'split-screen': speaker.SplitScreen, 'push-in': speaker.PushIn, 'kinetic-captions': speaker.KineticCaptions, 'background-blur': speaker.BackgroundBlur,
  'floating-graphics': speaker.FloatingGraphics, 'full-screen': speaker.FullScreen, 'lower-third': speaker.LowerThird, 'picture-in-picture': speaker.PictureInPicture,
  'comment-keyword': conversion.CommentKeyword, 'follow-prompt': conversion.FollowPrompt, 'resource-reveal': conversion.ResourceReveal, 'book-showcase': conversion.BookShowcase,
  'stat-pop': overlays.StatPop, 'keyword-pill': overlays.KeywordPill, 'callout-arrow': overlays.CalloutArrow, 'text-bubble': overlays.TextBubble, 'review-stars': overlays.ReviewStars,
  'progress-steps': overlays.ProgressSteps, 'price-slash': overlays.PriceSlash, 'calendar-fill': overlays.CalendarFill, 'toast-stack': overlays.ToastStack, 'timeline-bar': overlays.TimelineBar,
  spotlight: overlays.Spotlight, 'chapter-card': overlays.ChapterCard, 'logo-sting': overlays.LogoSting,
  countdown: conversion.Countdown, 'affiliate-offer': conversion.AffiliateOffer, 'qr-reveal': conversion.QrReveal, 'branded-outro': conversion.BrandedOutro,
};

/** Every scene with sample data. Metadata lives in src/catalog.json so scripts can read it too. */
export const catalog: SceneEntry[] = (data as Omit<SceneEntry, 'component'>[]).map((d) => {
  const component = components[d.id];
  if (!component) throw new Error('Catalog entry without a component: ' + d.id);
  return {...d, component};
});

/** Layout names from the first prototype mapped to the scenes that replaced them. */
const legacy: Record<string, string> = {metric: 'revenue-counter', list: 'numbered-list', steps: 'step-guide', cards: 'checklist', bars: 'bar-chart', comparison: 'comparison-table', quote: 'quote', cta: 'branded-outro'};

export const sceneId = (d: SceneData) => (d.id && components[d.id] ? d.id : legacy[d.layout ?? ''] ?? (d.layout && components[d.layout] ? d.layout : 'numbered-list'));

/** Render any catalog scene from plan data. Unknown ids fall back to a numbered list instead of failing a render. */
export const Scene: React.FC<SceneData> = (props) => {
  const parent = useBrand();
  const id = sceneId(props);
  const Component = components[id];
  const d: SceneData = {...props};
  if (!props.id && props.layout === 'bars' && !d.labels) d.labels = d.items;
  if (!props.id && props.layout === 'quote' && !d.quote) d.quote = d.items?.[0] ?? d.subtitle ?? d.title;
  if (!props.id && props.layout === 'cta' && !d.subtitle) d.subtitle = d.items?.[0];
  const b = props.accent ? resolveBrand({...parent, accent: props.accent}) : parent;
  return (
    <BrandContext.Provider value={b}>
      <Component {...d} />
    </BrandContext.Provider>
  );
};
