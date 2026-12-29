import { describe, expect, it, vi, afterEach } from 'vitest';
import {
  connectBridge,
  errorMessage,
  getNativeStatus,
  isBridgeConnected,
  streamChat,
} from '@/lib/bridge';

function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function sseResponse(events: object[]): Response {
  const body = events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join('');
  const stream = new ReadableStream({
    start(controller) {
      // Split mid-event to prove the parser buffers across chunks.
      const encoded = new TextEncoder().encode(body);
      const half = Math.floor(encoded.length / 2);
      controller.enqueue(encoded.slice(0, half));
      controller.enqueue(encoded.slice(half));
      controller.close();
    },
  });
  return new Response(stream, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
}

afterEach(() => {
  vi.unstubAllGlobals();
  delete window.__MAYA_BRIDGE__;
});

describe('bridge client', () => {
  it('connects through window.__MAYA_BRIDGE__ and sends bearer token', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/health')) {
        return jsonResponse({ ok: true, service: 'maya-bridge', version: '2.0.0' });
      }
      if (url.endsWith('/api/native/status')) {
        const headers = new Headers(init?.headers);
        expect(headers.get('Authorization')).toBe('Bearer secret-token');
        return jsonResponse({
          python: { name: 'Python', available: true, active: true },
          rust: { name: 'Rust', available: true, active: true },
          cpp: { name: 'C++', available: true, active: true },
        });
      }
      return jsonResponse({ detail: 'Not found' }, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    window.__MAYA_BRIDGE__ = { baseUrl: 'http://127.0.0.1:4321/', token: 'secret-token' };

    const status = await connectBridge();
    expect(status.state).toBe('ready');
    expect(isBridgeConnected()).toBe(true);

    const native = await getNativeStatus();
    expect(native.rust.active).toBe(true);
  });

  it('reports a helpful error when the manual bridge target is silent', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    window.__MAYA_BRIDGE__ = { baseUrl: 'http://127.0.0.1:59999' };
    const status = await connectBridge();
    expect(status.state).toBe('error');
    expect(status.error).toContain('59999');
    expect(isBridgeConnected()).toBe(false);
  });

  it('parses chunked SSE chat events and surfaces API errors', async () => {
    const fetchMock = vi.fn(async () => {
      const url = String('');
      void url;
      return jsonResponse({ ok: true, service: 'maya-bridge' });
    });
    vi.stubGlobal('fetch', fetchMock);
    window.__MAYA_BRIDGE__ = { baseUrl: 'http://127.0.0.1:4321', token: 't' };
    await connectBridge();

    const events: unknown[] = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        sseResponse([
          { type: 'chunk', text: 'Hel' },
          { type: 'chunk', text: 'lo' },
          { type: 'done', chat: { messages: [], persona: 'maya' } },
        ]),
      ),
    );
    await streamChat('hi', null, (event) => events.push(event));
    expect(events).toHaveLength(3);
    expect(events[0]).toEqual({ type: 'chunk', text: 'Hel' });
    expect((events[2] as { type: string }).type).toBe('done');

    vi.stubGlobal(
      'fetch',
      vi.fn(async () => jsonResponse({ detail: 'Message is empty.' }, 400)),
    );
    await expect(streamChat('', null, () => undefined)).rejects.toThrow('Message is empty.');
  });

  it('formats ApiError messages', () => {
    expect(errorMessage(new Error('boom'))).toBe('boom');
    expect(errorMessage('plain')).toBe('plain');
  });
});
