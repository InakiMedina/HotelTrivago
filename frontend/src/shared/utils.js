export const ROOM_TYPE_LABELS = {
  single: 'Single',
  double: 'Double',
  suite: 'Suite',
};

export const AMENITY_LABELS = {
  wifi: 'Wi-Fi',
  balcony: 'Balcony',
  minibar: 'Minibar',
};

export const CARD_BRAND_LABELS = {
  visa: 'Visa',
  mastercard: 'Mastercard',
  amex: 'American Express',
};

export const ROLE_LABELS = {
  anonymous: 'Visitor',
  user: 'Client',
  booking_staff: 'Booking Staff',
  cleaning_staff: 'Cleaning Staff',
  admin: 'Administrator',
};

export const EMPLOYEE_ROLES = ['booking_staff', 'cleaning_staff', 'admin'];

const HTML_ESCAPE_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

export function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value).replace(/[&<>"']/g, (char) => HTML_ESCAPE_MAP[char]);
}

export function getRoomTypeLabel(code) {
  return ROOM_TYPE_LABELS[String(code || '').toLowerCase()] || escapeHtml(code);
}

export function getAmenityLabel(code) {
  return AMENITY_LABELS[String(code || '').toLowerCase()] || escapeHtml(code);
}

export function formatAmenities(amenities = []) {
  return amenities.map((item) => getAmenityLabel(item)).join(', ');
}

export function getRoleLabel(role) {
  return ROLE_LABELS[role] || escapeHtml(role);
}

export function getRoomPricePesos(room) {
  if (typeof room?.price === 'number') return room.price;
  if (typeof room?.price_cents === 'number') return room.price_cents / 100;
  return 0;
}

export function formatMxnFromRoom(room) {
  const pesos = getRoomPricePesos(room);
  const formatted = pesos % 1 === 0 ? String(pesos) : pesos.toFixed(2);
  return `$${formatted} MXN`;
}

export function getTodayIsoDate() {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function addDaysIso(baseIso, days) {
  const date = new Date(`${baseIso}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

export function diffDays(checkInIso, checkOutIso) {
  if (!checkInIso || !checkOutIso) return NaN;
  const start = new Date(`${checkInIso}T00:00:00Z`);
  const end = new Date(`${checkOutIso}T00:00:00Z`);
  return Math.round((end - start) / (1000 * 60 * 60 * 24));
}

export function validateEmail(email) {
  const normalized = String(email || '').trim();
  if (!normalized || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalized)) {
    return 'invalid email';
  }
  return null;
}

export function validatePassword(password) {
  const value = String(password || '');
  if (value.length < 8 || value.length > 64) {
    return 'password length must be between 8 and 64 characters';
  }
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) {
    return 'Password must include at least one letter and one number.';
  }
  return null;
}

export function validateSearchCriteria({ checkIn, checkOut, guests, rooms }) {
  const errors = [];
  const today = getTodayIsoDate();

  if (!checkIn) {
    errors.push('Check-in date is required.');
  } else if (checkIn < today) {
    errors.push('Check-in date must be today or later.');
  }

  if (!checkOut) {
    errors.push('Check-out date is required.');
  } else if (checkIn) {
    const nights = diffDays(checkIn, checkOut);
    if (Number.isNaN(nights) || nights < 1 || nights > 30) {
      errors.push('Stay duration must be between 1 and 30 nights.');
    }
  }

  const guestCount = Number(guests);
  const roomCount = Number(rooms);

  if (!Number.isInteger(guestCount) || guestCount < 1 || guestCount > 10) {
    errors.push('Guests must be between 1 and 10.');
  }
  if (!Number.isInteger(roomCount) || roomCount < 1 || roomCount > 5) {
    errors.push('Rooms must be between 1 and 5.');
  }
  if (
    Number.isInteger(guestCount) &&
    Number.isInteger(roomCount) &&
    guestCount >= 1 &&
    roomCount >= 1
  ) {
    if (roomCount > guestCount) {
      errors.push('Rooms cannot exceed the number of guests.');
    }
    if (guestCount / 4 > roomCount) {
      errors.push('Maximum average capacity is 4 guests per room.');
    }
  }

  return errors;
}

export function validatePriceRange(minPrice, maxPrice) {
  const hasMin = minPrice !== '' && minPrice !== null && minPrice !== undefined;
  const hasMax = maxPrice !== '' && maxPrice !== null && maxPrice !== undefined;

  const min = hasMin ? Number(minPrice) : null;
  const max = hasMax ? Number(maxPrice) : null;

  if (min !== null && (Number.isNaN(min) || min < 0)) {
    return 'Minimum price must be 0 or greater.';
  }
  if (max !== null && (Number.isNaN(max) || max < 0)) {
    return 'Maximum price must be 0 or greater.';
  }
  if (min !== null && max !== null && min > max) {
    return 'Minimum price cannot be greater than maximum price.';
  }
  return null;
}

export function getDisplayName(user) {
  if (!user) return '';
  const full = [user.first_name, user.last_name]
    .filter(Boolean)
    .join(' ')
    .trim();
  return full || user.email || '';
}
