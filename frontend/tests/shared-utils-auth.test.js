import { beforeEach, describe, expect, test } from 'vitest';
import {
  clearSession,
  getPortalUrlForRole,
  getStoredUser,
  getToken,
  hasRole,
  isAuthenticated,
  isEmployeeRole,
  saveSession,
} from '../src/shared/auth.js';
import {
  addDaysIso,
  diffDays,
  escapeHtml,
  formatAmenities,
  formatMxnFromRoom,
  getAmenityLabel,
  getDisplayName,
  getRoleLabel,
  getRoomPricePesos,
  getRoomTypeLabel,
  getTodayIsoDate,
  validateEmail,
  validatePassword,
  validatePriceRange,
  validateSearchCriteria,
} from '../src/shared/utils.js';

describe('Shared Utils — Unit Tests', () => {
  test('escapeHtml sanitizes HTML characters and handles nullish values', () => {
    expect(escapeHtml(null)).toBe('');
    expect(escapeHtml(undefined)).toBe('');
    expect(escapeHtml(`<script>alert("x" & 'y')</script>`)).toBe(
      '&lt;script&gt;alert(&quot;x&quot; &amp; &#39;y&#39;)&lt;/script&gt;'
    );
  });

  test('label helpers map known codes and fall back to escaped values', () => {
    expect(getRoomTypeLabel('SINGLE')).toBe('Single');
    expect(getRoomTypeLabel('custom<tag>')).toBe('custom&lt;tag&gt;');
    expect(getRoomTypeLabel('')).toBe('');

    expect(getAmenityLabel('wifi')).toBe('Wi-Fi');
    expect(getAmenityLabel('spa')).toBe('spa');
    expect(getAmenityLabel(null)).toBe('');

    expect(formatAmenities()).toBe('');
    expect(formatAmenities(['wifi', 'balcony', 'minibar'])).toBe(
      'Wi-Fi, Balcony, Minibar'
    );

    expect(getRoleLabel('admin')).toBe('Administrator');
    expect(getRoleLabel('guest_vip')).toBe('guest_vip');
  });

  test('price helpers handle price, price_cents, decimals, and missing fields', () => {
    expect(getRoomPricePesos({ price: 1200 })).toBe(1200);
    expect(getRoomPricePesos({ price_cents: 150050 })).toBe(1500.5);
    expect(getRoomPricePesos({})).toBe(0);
    expect(getRoomPricePesos(null)).toBe(0);

    expect(formatMxnFromRoom({ price_cents: 150000 })).toBe('$1500 MXN');
    expect(formatMxnFromRoom({ price_cents: 150050 })).toBe('$1500.50 MXN');
  });

  test('date helpers compute ISO dates and day differences', () => {
    const today = getTodayIsoDate();
    const nextWeek = addDaysIso(today, 7);
    expect(diffDays(today, nextWeek)).toBe(7);
    expect(Number.isNaN(diffDays('', nextWeek))).toBe(true);
    expect(Number.isNaN(diffDays(today, ''))).toBe(true);
  });

  test('validateEmail accepts valid emails and rejects invalid formats', () => {
    expect(validateEmail('user@example.com')).toBeNull();
    expect(validateEmail('')).toBe('invalid email');
    expect(validateEmail('userexample.com')).toBe('invalid email');
    expect(validateEmail('user@')).toBe('invalid email');
  });

  test('validatePassword enforces length 8-64 and letter + number rule', () => {
    expect(validatePassword('ValidPass123')).toBeNull();
    expect(validatePassword('')).toContain('password length');
    expect(validatePassword('Abcde12')).toContain('password length');
    expect(validatePassword('A1'.repeat(33))).toContain('password length');
    expect(validatePassword('OnlyLetters')).toContain('one letter and one number');
    expect(validatePassword('12345678')).toContain('one letter and one number');
  });

  test('validateSearchCriteria covers dates, duration, guests, rooms, and capacity rules', () => {
    const today = getTodayIsoDate();
    const yesterday = addDaysIso(today, -1);
    const tomorrow = addDaysIso(today, 1);
    const in40Days = addDaysIso(today, 40);

    expect(
      validateSearchCriteria({
        checkIn: today,
        checkOut: tomorrow,
        guests: 2,
        rooms: 1,
      })
    ).toEqual([]);

    expect(
      validateSearchCriteria({
        checkIn: '',
        checkOut: '',
        guests: 0,
        rooms: 0,
      })
    ).toEqual([
      'Check-in date is required.',
      'Check-out date is required.',
      'Guests must be between 1 and 10.',
      'Rooms must be between 1 and 5.',
    ]);

    expect(
      validateSearchCriteria({
        checkIn: yesterday,
        checkOut: yesterday,
        guests: 11,
        rooms: 6,
      })
    ).toEqual([
      'Check-in date must be today or later.',
      'Stay duration must be between 1 and 30 nights.',
      'Guests must be between 1 and 10.',
      'Rooms must be between 1 and 5.',
    ]);

    expect(
      validateSearchCriteria({
        checkIn: today,
        checkOut: in40Days,
        guests: 1,
        rooms: 2,
      })
    ).toEqual([
      'Stay duration must be between 1 and 30 nights.',
      'Rooms cannot exceed the number of guests.',
    ]);

    expect(
      validateSearchCriteria({
        checkIn: today,
        checkOut: tomorrow,
        guests: 5,
        rooms: 1,
      })
    ).toEqual(['Maximum average capacity is 4 guests per room.']);
  });

  test('validatePriceRange validates bounds and min <= max', () => {
    expect(validatePriceRange('', '')).toBeNull();
    expect(validatePriceRange(null, undefined)).toBeNull();
    expect(validatePriceRange(500, 1500)).toBeNull();
    expect(validatePriceRange(-1, 1000)).toBe('Minimum price must be 0 or greater.');
    expect(validatePriceRange('abc', 1000)).toBe('Minimum price must be 0 or greater.');
    expect(validatePriceRange(100, -5)).toBe('Maximum price must be 0 or greater.');
    expect(validatePriceRange(100, 'xyz')).toBe('Maximum price must be 0 or greater.');
    expect(validatePriceRange(2000, 1000)).toBe(
      'Minimum price cannot be greater than maximum price.'
    );
  });

  test('getDisplayName falls back from full name to email to empty string', () => {
    expect(getDisplayName(null)).toBe('');
    expect(getDisplayName({ first_name: 'Ana', last_name: 'Lopez' })).toBe(
      'Ana Lopez'
    );
    expect(getDisplayName({ email: 'ana@example.com' })).toBe('ana@example.com');
    expect(getDisplayName({})).toBe('');
  });
});

describe('Shared Auth — Unit Tests', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  test('manages session storage, corrupted JSON, and authentication status', () => {
    expect(isAuthenticated()).toBe(false);
    expect(getStoredUser()).toBeNull();

    localStorage.setItem('hoteltrivago_user', '{invalid-json');
    expect(getStoredUser()).toBeNull();
    expect(localStorage.getItem('hoteltrivago_user')).toBeNull();

    saveSession({ token: 'tok-123' });
    expect(getToken()).toBe('tok-123');
    expect(isAuthenticated()).toBe(false);

    saveSession({ user: { email: 'u@example.com', role: 'user' } });
    expect(isAuthenticated()).toBe(true);

    clearSession();
    expect(getToken()).toBeNull();
    expect(getStoredUser()).toBeNull();
  });

  test('evaluates roles and portal URLs', () => {
    expect(isEmployeeRole('admin')).toBe(true);
    expect(isEmployeeRole('user')).toBe(false);

    expect(hasRole(null, ['admin'])).toBe(false);
    expect(hasRole({}, ['admin'])).toBe(false);
    expect(hasRole({ role: 'admin' }, ['admin'])).toBe(true);
    expect(hasRole({ role: 'user' }, ['admin'])).toBe(false);

    expect(getPortalUrlForRole('admin')).toBe('/employee/');
    expect(getPortalUrlForRole('user')).toBe('/client/');
  });
});
