import { z } from 'zod';
import { checkUrl, BLOCK } from './safety.mjs';

export const FORMATIVE_LOGIN = 'https://app.formative.com/login';

export function formativePage(value) {
  let url;
  try { url = new URL(value); } catch { return null; }
  if (checkUrl(url.href).level === BLOCK || url.origin !== 'https://app.formative.com') return null;
  return url;
}

export function createFormativeTool({ open, front, read, act, ask, isYes, allowActions }) {
  async function active() {
    const current = await front();
    const url = formativePage(current?.url);
    if (!url || /(?:^|\/)(?:login|signup|register|auth|oauth|sso|callback)(?:\/|$)/i.test(url.pathname)) {
      throw new Error('Open the Formative assignment and sign in yourself if prompted.');
    }
    if (current.window == null) throw new Error('The active Formative window could not be verified.');
    return { location: url.href, window: current.window };
  }

  return {
    name: 'formative',
    description: 'Work in the Formative assignment open in the foreground. Open takes the official login or a supplied Formative URL. Read shows the assignment. Fill enters one reviewed text answer by visible field label. Submit requires a separate user confirmation. The user handles sign-in. Read before filling or submitting.',
    parameters: z.discriminatedUnion('action', [
      z.object({ action: z.literal('open'), url: z.string().max(2048).optional() }),
      z.object({ action: z.literal('read') }),
      z.object({ action: z.literal('fill'), field: z.string().trim().min(1).max(180), answer: z.string().max(8000) }),
      z.object({ action: z.literal('submit'), label: z.string().trim().min(1).max(100) }),
    ]),
    executionMode: 'sequential',
    execute: async (args, ctx) => {
      if (args.action === 'open') {
        const url = formativePage(args.url ?? FORMATIVE_LOGIN);
        if (!url) throw new Error('Use an official app.formative.com link.');
        return open(url.href);
      }
      const first = await active();
      const target = `window:${first.window}`;
      if (args.action === 'read') return read(target);
      if (!allowActions()) throw new Error('App actions are switched off.');
      if (args.action === 'submit' && !/^submit(?:\s+(?:assignment|formative|answers?|responses?|work))?$/i.test(args.label)) {
        throw new Error('Choose the visible Submit control on the assignment.');
      }
      if (args.action === 'fill' && /password|passcode|security code|verification code|username/i.test(args.field)) {
        throw new Error('Sign-in fields are handled by the user.');
      }
      const question = args.action === 'submit'
        ? `Submit the assignment currently open in Formative? Review your answers before allowing this.`
        : `Enter the reviewed answer in Formative field “${args.field}”?`;
      const accepted = await ask({
        placeholder: question, choices: ['Allow', "Don't allow"], always: true,
        ...(args.action === 'fill' ? { prompt: `${question}\n\n${args.answer}` } : {}),
      }, ctx?.signal);
      ctx?.signal?.throwIfAborted();
      if (!isYes(accepted)) throw new Error('Formative action was declined.');
      const second = await active();
      if (second.location !== first.location || second.window !== first.window || !allowActions()) {
        throw new Error('The assignment or permissions changed. Review the current page again.');
      }
      const steps = args.action === 'fill'
        ? [{ do: 'fill', field: args.field, text: args.answer }]
        : [{ do: 'click_text', text: args.label }];
      return act(target, steps, ctx);
    },
  };
}
