/// <reference types="node" />

import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { anonymize, toE164 } from '../src/services/anonymize';

describe('toE164', () => {
  it('normalizes an international number', () => {
    assert.equal(toE164('+34 612 345 678'), '+34612345678');
  });

  it('converts an international number with 00 prefix', () => {
    assert.equal(toE164('0034612345678'), '+34612345678');
  });

  it('accepts a Spanish mobile number without prefix', () => {
    assert.equal(toE164('612345678'), '+34612345678');
  });

  it('accepts a Spanish number in the 400 range', () => {
    assert.equal(toE164('400123456'), '+34400123456');
  });

  it('removes spaces, hyphens and parentheses', () => {
    assert.equal(toE164('+34 (612) 345-678'), '+34612345678');
  });

  it('returns null for an invalid number', () => {
    assert.equal(toE164('12345'), null);
  });

  it('returns null for a number containing letters', () => {
    assert.equal(toE164('612ABC678'), null);
  });

  it('returns null for an empty string', () => {
    assert.equal(toE164(''), null);
  });
});

describe('anonymize', () => {
  it('anonymizes a Spanish IBAN', () => {
    const result = anonymize('IBAN: ES9121000418450200051332');

    assert.equal(result.text, 'IBAN: [IBAN]');
    assert.deepEqual(result.entities, ['IBAN']);
  });

  it('anonymizes a bank card number', () => {
    const result = anonymize('Card: 4532015112830366');

    assert.equal(result.text, 'Card: [CARD]');
    assert.deepEqual(result.entities, ['CARD']);
  });

  it('anonymizes a Spanish DNI', () => {
    const result = anonymize('DNI: 12345678Z');

    assert.equal(result.text, 'DNI: [ID_NUMBER]');
    assert.deepEqual(result.entities, ['ID_NUMBER']);
  });

  it('anonymizes a Spanish NIE', () => {
    const result = anonymize('NIE: X1234567L');

    assert.equal(result.text, 'NIE: [ID_NUMBER]');
    assert.deepEqual(result.entities, ['ID_NUMBER']);
  });

  it('anonymizes an email address', () => {
    const result = anonymize('Email: laura@example.com');

    assert.equal(result.text, 'Email: [EMAIL]');
    assert.deepEqual(result.entities, ['EMAIL']);
  });

  it('anonymizes a Spanish mobile phone number', () => {
    const result = anonymize('Phone: 612 345 678');

    assert.equal(result.text, 'Phone: [PHONE]');
    assert.deepEqual(result.entities, ['PHONE']);
  });

  it('anonymizes an address', () => {
    const result = anonymize('Address: Calle Mayor 12');

    assert.equal(result.text, 'Address: [ADDRESS]');
    assert.deepEqual(result.entities, ['ADDRESS']);
  });

  it('anonymizes multiple entity types in the same text', () => {
    const input =
      'Contact: laura@example.com, phone: 612345678, DNI: 12345678Z';

    const result = anonymize(input);

    assert.equal(
      result.text,
      'Contact: [EMAIL], phone: [PHONE], DNI: [ID_NUMBER]'
    );

    assert.deepEqual(result.entities, [
      'ID_NUMBER',
      'EMAIL',
      'PHONE'
    ]);
  });

  it('does not duplicate entity types when repeated', () => {
    const result = anonymize(
      'Emails: laura@example.com and test@example.com'
    );

    assert.equal(
      result.text,
      'Emails: [EMAIL] and [EMAIL]'
    );

    assert.deepEqual(result.entities, ['EMAIL']);
  });

  it('preserves text without sensitive information', () => {
    const input = 'Hello, this is a normal message.';

    const result = anonymize(input);

    assert.equal(result.text, input);
    assert.deepEqual(result.entities, []);
  });

  it('returns an empty result for empty input', () => {
    const result = anonymize('');

    assert.equal(result.text, '');
    assert.deepEqual(result.entities, []);
  });

  it('anonymizes lowercase Spanish identification numbers', () => {
    const dni = anonymize('DNI: 12345678z');
    const nie = anonymize('NIE: x1234567l');

    assert.equal(dni.text, 'DNI: [ID_NUMBER]');
    assert.equal(nie.text, 'NIE: [ID_NUMBER]');
    assert.deepEqual(dni.entities, ['ID_NUMBER']);
    assert.deepEqual(nie.entities, ['ID_NUMBER']);
  });

  it('anonymizes an IBAN with spaces between groups', () => {
    const result = anonymize('IBAN: ES91 2100 0418 4502 0005 1332');

    assert.equal(result.text, 'IBAN: [IBAN]');
    assert.deepEqual(result.entities, ['IBAN']);
  });

  it('anonymizes an email with a subdomain', () => {
    const result = anonymize('Email: laura@mail.example.com');

    assert.equal(result.text, 'Email: [EMAIL]');
    assert.deepEqual(result.entities, ['EMAIL']);
  });

  it('preserves line breaks when anonymizing multiple lines', () => {
    const input = 'Email: laura@example.com\nPhone: 612345678';

    const result = anonymize(input);

    assert.equal(result.text, 'Email: [EMAIL]\nPhone: [PHONE]');
    assert.deepEqual(result.entities, ['EMAIL', 'PHONE']);
  });
});
