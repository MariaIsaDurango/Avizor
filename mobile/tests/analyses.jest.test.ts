
import { beforeEach, describe, expect, it, jest } from '@jest/globals';

import { apiFetch } from '../src/services/api';
import { getVerdict, submitAnalysis, type Verdict } from '../src/services/analyses';

jest.mock('../src/services/api', () => ({
  apiFetch: jest.fn(),
  getToken: jest.fn(),
}));

jest.mock('expo-file-system/legacy', () => ({}));

const mockApiFetch = jest.mocked(apiFetch);

const mockVerdict = {
  analysis_id: 'test-analysis-001',
  phase: 'fast',
  risk_level: 'green',
  threat_type: 'none',
  action: 'allow',
  block_template: null,
  confidence: 0.95,
  final: true,
  retry_after_ms: null,
  issued_at: '2026-12-02T10:00:00.000Z',
} as Verdict;

function createResponse(
  data: unknown,
  ok = true,
): Response {
  return {
    ok,
    json: jest.fn().mockImplementation(async () => data),
  } as unknown as Response;
}

describe('submitAnalysis', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('envía texto correctamente a la API', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    const result = await submitAnalysis(
      'device-001',
      'text',
      'Hola, este es un mensaje de prueba.',
    );

    expect(result).toEqual(mockVerdict);
    expect(mockApiFetch).toHaveBeenCalledTimes(1);

    const [path, options] = mockApiFetch.mock.calls[0];

    expect(path).toBe('/api/v1/analyses');
    expect(options?.method).toBe('POST');

    const body = JSON.parse(options?.body as string);

    expect(body.device_id).toBe('device-001');
    expect(body.input_type).toBe('text');
    expect(body.channel).toBe('manual');
    expect(body.origin).toBe('manual');
    expect(body.content.text).toBe('Hola, este es un mensaje de prueba.');
    expect(body.content.anonymization.applied).toBe(true);
  });

  it('normaliza una URL añadiendo https cuando no tiene protocolo', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    await submitAnalysis(null, 'url', 'example.com');

    const [, options] = mockApiFetch.mock.calls[0];
    const body = JSON.parse(options?.body as string);

    expect(body.content.text).toBe('https://example.com');
    expect(body.content.urls).toEqual(['https://example.com']);
  });

  it('conserva una URL que ya tiene protocolo', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    await submitAnalysis(null, 'url', 'https://example.com');

    const [, options] = mockApiFetch.mock.calls[0];
    const body = JSON.parse(options?.body as string);

    expect(body.content.text).toBe('https://example.com');
    expect(body.content.urls).toEqual(['https://example.com']);
  });

  it('normaliza un teléfono español al formato E.164', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    await submitAnalysis(null, 'phone_number', '612345678');

    const [, options] = mockApiFetch.mock.calls[0];
    const body = JSON.parse(options?.body as string);

    expect(body.sender).toEqual({
      type: 'phone',
      value: '+34612345678',
    });

    expect(body.input_type).toBe('phone_number');
  });

  it('rechaza un teléfono no válido sin llamar a la API', async () => {
    await expect(
      submitAnalysis(null, 'phone_number', '123'),
    ).rejects.toThrow();

    expect(mockApiFetch).not.toHaveBeenCalled();
  });

  it('lanza el error devuelto por la API cuando la respuesta no es correcta', async () => {
    mockApiFetch.mockResolvedValue(
      createResponse({ detail: 'Error de prueba' }, false),
    );

    await expect(
      submitAnalysis(null, 'text', 'Mensaje de prueba'),
    ).rejects.toThrow('Error de prueba');
  });

  it('getVerdict devuelve correctamente el resultado de un análisis', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    const result = await getVerdict('test-analysis-001');

    expect(result).toEqual(mockVerdict);
    expect(mockApiFetch).toHaveBeenCalledWith(
      '/api/v1/analyses/test-analysis-001/verdict',
    );
  });

  it('getVerdict lanza un error cuando la API responde incorrectamente', async () => {
    mockApiFetch.mockResolvedValue(
      createResponse({ detail: 'No se ha encontrado el análisis' }, false),
    );

    await expect(
      getVerdict('invalid-analysis'),
    ).rejects.toThrow('No se ha encontrado el análisis');
  });


  it('anonimiza los datos personales antes de enviar el texto', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    const personalText = 'Contacta conmigo en laura@example.com';

    await submitAnalysis(null, 'text', personalText);

    const [, options] = mockApiFetch.mock.calls[0];
    const body = JSON.parse(options?.body as string);

    expect(body.content.text).not.toContain('laura@example.com');
    expect(body.content.anonymization.applied).toBe(true);
    expect(body.content.anonymization.redacted_entities.length).toBeGreaterThan(0);
  });

  it('utiliza channel y origin cuando se proporcionan opciones', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    await submitAnalysis(
      'device-001',
      'text',
      'Mensaje de prueba',
      {
        channel: 'sms',
        origin: 'automatic',
      },
    );

    const [, options] = mockApiFetch.mock.calls[0];
    const body = JSON.parse(options?.body as string);

    expect(body.channel).toBe('sms');
    expect(body.origin).toBe('automatic');
  });

  it('omite device_id cuando su valor es null', async () => {
    mockApiFetch.mockResolvedValue(createResponse(mockVerdict));

    await submitAnalysis(null, 'text', 'Mensaje de prueba');

    const [, options] = mockApiFetch.mock.calls[0];
    const body = JSON.parse(options?.body as string);

    expect(body).not.toHaveProperty('device_id');
  });

  it('utiliza el mensaje genérico cuando la API no devuelve detail', async () => {
    mockApiFetch.mockResolvedValue(createResponse({}, false));

    await expect(
      submitAnalysis(null, 'text', 'Mensaje de prueba'),
    ).rejects.toThrow('Error al analizar el contenido.');
  });
});
