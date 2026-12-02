import { vi } from 'vitest';

function jsonResponse(status, data) {
  const cloned = JSON.parse(JSON.stringify(data));
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: {
      get: (name) =>
        name.toLowerCase() === 'content-type' ? 'application/json' : null,
    },
    json: async () => cloned,
    text: async () => JSON.stringify(cloned),
  };
}

function toSafeUser(user) {
  const safeUser = { ...user };
  delete safeUser.password;
  return safeUser;
}

export function createMockBackend(config = {}) {
  const { failRoutes = {}, roomsEnvelope = null } = config;

  const users = [
    {
      _id: '000000000000000000000001',
      email: 'client1@example.com',
      password: 'Client1Pass',
      role: 'user',
      first_name: 'Client',
      last_name: 'One',
    },
    {
      _id: '000000000000000000000002',
      email: 'client2@example.com',
      password: 'Client2Pass',
      role: 'user',
      first_name: 'Client',
      last_name: 'Two',
    },
    {
      _id: '000000000000000000000003',
      email: 'admin@example.com',
      password: 'AdminPass123',
      role: 'admin',
      first_name: 'Hotel',
      last_name: 'Admin',
    },
    {
      _id: '000000000000000000000004',
      email: 'booking1@example.com',
      password: 'Booking1Pass',
      role: 'booking_staff',
      first_name: 'Booking Staff',
      last_name: 'One',
    },
    {
      _id: '000000000000000000000005',
      email: 'cleaning1@example.com',
      password: 'Cleaning1Pass',
      role: 'cleaning_staff',
      first_name: 'Cleaning Staff',
      last_name: 'One',
    },
  ];

  const rooms = [
    {
      _id: 'R-001',
      name: 'Standard Double',
      room_type: 'double',
      description: 'A comfortable room with one queen bed for up to two guests.',
      price_cents: 100000,
      amenities: ['wifi'],
      photos: [
        { url: '/images/rooms/r-001-1.jpg', alt: 'Standard Double, photo 1' },
      ],
      max_guests: 2,
      bed_configuration: '1 Queen Bed',
      active: true,
    },
    {
      _id: 'R-002',
      name: 'Deluxe Double',
      room_type: 'double',
      description: 'A spacious room with two double beds and a private balcony.',
      price_cents: 150000,
      amenities: ['wifi', 'balcony'],
      photos: [
        { url: '/images/rooms/r-002-1.jpg', alt: 'Deluxe Double, photo 1' },
        { url: '/images/rooms/r-002-2.jpg', alt: 'Deluxe Double, photo 2' },
        { url: '/images/rooms/r-002-3.jpg', alt: 'Deluxe Double, photo 3' },
      ],
      max_guests: 4,
      bed_configuration: '2 Double Beds',
      active: true,
    },
    {
      _id: 'R-003',
      name: 'Junior Suite',
      room_type: 'suite',
      description: 'A suite with one king bed, a sofa bed and a minibar.',
      price_cents: 200000,
      amenities: ['wifi', 'minibar'],
      photos: [
        { url: '/images/rooms/r-003-1.jpg', alt: 'Junior Suite, photo 1' },
      ],
      max_guests: 4,
      bed_configuration: '1 King Bed + Sofa Bed',
      active: true,
    },
    {
      _id: 'R-004',
      name: 'Master Suite',
      room_type: 'suite',
      description:
        'Our largest suite, with a king bed, two single beds, a balcony and a minibar.',
      price_cents: 250000,
      amenities: ['wifi', 'balcony', 'minibar'],
      photos: [
        { url: '/images/rooms/r-004-1.jpg', alt: 'Master Suite, photo 1' },
      ],
      max_guests: 4,
      bed_configuration: '1 King Bed + 2 Single Beds',
      active: true,
    },
    {
      _id: 'R-005',
      name: 'Single',
      room_type: 'single',
      description: 'A compact room with one single bed, ideal for solo travelers.',
      price_cents: 45000,
      amenities: ['wifi'],
      photos: [{ url: '/images/rooms/r-005-1.jpg', alt: 'Single, photo 1' }],
      max_guests: 1,
      bed_configuration: '1 Single Bed',
      active: true,
    },
  ];

  const reservations = [];
  const checkIns = [];
  const usedResetTokens = new Set();

  const fetchMock = vi.fn(async (rawUrl, options = {}) => {
    const method = (options.method || 'GET').toUpperCase();
    const parsedUrl = new URL(rawUrl, 'http://localhost:5173');
    const pathname = parsedUrl.pathname;
    const routeKey = `${method} ${pathname}`;

    if (failRoutes[routeKey]) {
      const override = failRoutes[routeKey];
      if (override instanceof Error) {
        throw override;
      }
      return jsonResponse(override.status || 500, override.body || { error: 'Server error' });
    }

    const body =
      options.body && typeof options.body === 'string'
        ? JSON.parse(options.body)
        : null;

    if (method === 'GET' && pathname === '/health') {
      return jsonResponse(200, { status: 'ok' });
    }

    if (method === 'GET' && pathname === '/api/rooms') {
      let filtered = rooms.filter((r) => r.active !== false);

      const roomType = parsedUrl.searchParams.get('room_type');
      const minPrice = parsedUrl.searchParams.get('min_price');
      const maxPrice = parsedUrl.searchParams.get('max_price');
      const amenities = parsedUrl.searchParams.getAll('amenities');
      const sort = parsedUrl.searchParams.get('sort');

      if (roomType) {
        filtered = filtered.filter((r) => r.room_type === roomType);
      }
      if (minPrice) {
        filtered = filtered.filter(
          (r) => r.price_cents / 100 >= Number(minPrice)
        );
      }
      if (maxPrice) {
        filtered = filtered.filter(
          (r) => r.price_cents / 100 <= Number(maxPrice)
        );
      }
      if (amenities.length > 0) {
        filtered = filtered.filter((r) =>
          amenities.every((a) => r.amenities.includes(a))
        );
      }
      if (sort === 'price_asc') {
        filtered.sort((a, b) => a.price_cents - b.price_cents);
      } else if (sort === 'price_desc') {
        filtered.sort((a, b) => b.price_cents - a.price_cents);
      }

      if (roomsEnvelope === 'rooms') {
        return jsonResponse(200, { rooms: filtered });
      }
      if (roomsEnvelope === 'items') {
        return jsonResponse(200, { items: filtered });
      }
      return jsonResponse(200, filtered);
    }

    if (method === 'GET' && pathname.startsWith('/api/rooms/')) {
      const roomId = decodeURIComponent(pathname.slice('/api/rooms/'.length));
      const room = rooms.find((r) => r._id === roomId && r.active !== false);
      if (!room) {
        return jsonResponse(404, { error: 'Room not found' });
      }
      return jsonResponse(200, room);
    }

    if (method === 'POST' && pathname === '/api/auth/register') {
      const email = String(body?.email || '')
        .trim()
        .toLowerCase();
      if (users.some((u) => u.email.toLowerCase() === email)) {
        return jsonResponse(409, { error: 'email already registered' });
      }
      const created = {
        _id: `0000000000000000000000${String(users.length + 1).padStart(2, '0')}`,
        email,
        password: body.password,
        role: 'user',
        first_name: body.first_name || '',
        last_name: body.last_name || '',
      };
      users.push(created);
      return jsonResponse(201, { user: toSafeUser(created) });
    }

    if (method === 'POST' && pathname === '/api/auth/login') {
      const email = String(body?.email || '')
        .trim()
        .toLowerCase();
      const found = users.find(
        (u) => u.email.toLowerCase() === email && u.password === body?.password
      );
      if (!found) {
        return jsonResponse(401, { error: 'Invalid email or password' });
      }
      return jsonResponse(200, {
        token: `mock-jwt-${found.role}`,
        user: toSafeUser(found),
      });
    }

    if (method === 'POST' && pathname === '/api/auth/logout') {
      return jsonResponse(200, { ok: true });
    }

    if (method === 'GET' && pathname === '/api/auth/me') {
      return jsonResponse(200, { user: toSafeUser(users[0]) });
    }

    if (method === 'POST' && pathname === '/api/auth/password-reset/request') {
      return jsonResponse(200, { ok: true });
    }

    if (method === 'POST' && pathname === '/api/auth/password-reset/confirm') {
      const token = String(body?.token || '');
      if (!token || token === 'expired-token' || usedResetTokens.has(token)) {
        return jsonResponse(400, { error: 'Reset token is invalid or already used' });
      }
      usedResetTokens.add(token);
      return jsonResponse(200, { ok: true });
    }

    if (method === 'POST' && pathname === '/api/reservations') {
      const created = {
        id: `RES-${String(reservations.length + 1).padStart(3, '0')}`,
        status: 'Virtual_Reserved',
        ...body,
      };
      reservations.push(created);
      return jsonResponse(201, created);
    }

    if (method === 'POST' && pathname === '/api/admin/rooms') {
      const nextId = `R-${String(rooms.length + 1).padStart(3, '0')}`;
      const created = { _id: nextId, active: true, ...body };
      rooms.push(created);
      return jsonResponse(201, created);
    }

    if (method === 'PUT' && pathname.startsWith('/api/admin/rooms/')) {
      const roomId = decodeURIComponent(
        pathname.slice('/api/admin/rooms/'.length)
      );
      const idx = rooms.findIndex((r) => r._id === roomId);
      if (idx === -1) return jsonResponse(404, { error: 'Room not found' });
      rooms[idx] = { ...rooms[idx], ...body };
      return jsonResponse(200, rooms[idx]);
    }

    if (method === 'DELETE' && pathname.startsWith('/api/admin/rooms/')) {
      const roomId = decodeURIComponent(
        pathname.slice('/api/admin/rooms/'.length)
      );
      const target = rooms.find((r) => r._id === roomId);
      if (!target) return jsonResponse(404, { error: 'Room not found' });
      target.active = false;
      return jsonResponse(200, { active: false });
    }

    if (method === 'POST' && pathname === '/api/check-in') {
      checkIns.push(body);
      return jsonResponse(200, { ok: true, ...body });
    }

    return jsonResponse(404, {
      error: `Unmocked endpoint: ${method} ${pathname}`,
    });
  });

  globalThis.fetch = fetchMock;

  return { fetchMock, users, rooms, reservations, checkIns };
}
