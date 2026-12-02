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

  const roomUnits = [
    {
      _id: '101',
      floor: 1,
      room_type_id: 'R-005',
      occupancy: 'vacant',
      cleanliness: 'clean',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '201',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'vacant',
      cleanliness: 'clean',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '202',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'occupied',
      cleanliness: 'dirty',
      out_of_order: false,
      guest_name: 'Client One',
    },
    {
      _id: '203',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'vacant',
      cleanliness: 'dirty',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '204',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'occupied',
      cleanliness: 'cleaning',
      out_of_order: false,
      guest_name: 'Client Two',
    },
  ];

  const staffMembers = [
    {
      id: '000000000000000000000004',
      name: 'Booking Staff One',
      email: 'booking1@example.com',
      role: 'booking_staff',
      hourly_rate: 120,
      hours_worked: 32,
      metric_label: 'Check-ins completed',
      metric_value: 14,
      status: 'active',
    },
    {
      id: '000000000000000000000005',
      name: 'Cleaning Staff One',
      email: 'cleaning1@example.com',
      role: 'cleaning_staff',
      hourly_rate: 90,
      hours_worked: 28,
      metric_label: 'Rooms cleaned',
      metric_value: 21,
      status: 'active',
    },
  ];

  const payouts = [];
  const paymentCards = [];
  const reservations = [
    {
      id: 'RES-202',
      room_type_id: 'R-001',
      room_unit_id: '202',
      check_in: '2026-12-01',
      check_out: '2026-12-03',
      status: 'checked_in',
    },
  ];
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
      return jsonResponse(
        override.status || 500,
        override.body || { error: 'Server error' }
      );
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
        return jsonResponse(200, { rooms: filtered, count: filtered.length });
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
      return jsonResponse(200, { room });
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
        return jsonResponse(400, {
          error: 'Reset token is invalid or already used',
        });
      }
      usedResetTokens.add(token);
      return jsonResponse(200, { ok: true });
    }

    if (method === 'GET' && pathname === '/api/reservations') {
      return jsonResponse(200, { reservations });
    }

    if (method === 'GET' && pathname === '/api/payment-cards') {
      return jsonResponse(200, { cards: paymentCards });
    }

    if (method === 'POST' && pathname === '/api/payment-cards') {
      const card = {
        id: `CARD-${String(paymentCards.length + 1).padStart(3, '0')}`,
        holder_name: body.holder_name,
        brand: 'visa',
        last4: String(body.card_number).replace(/\D/g, '').slice(-4),
        exp_month: body.exp_month,
        exp_year: body.exp_year,
      };
      paymentCards.push(card);
      return jsonResponse(201, { card });
    }

    if (method === 'POST' && pathname === '/api/reservations') {
      const created = {
        id: `RES-${String(reservations.length + 1).padStart(3, '0')}`,
        status: 'reserved',
        ...body,
      };
      reservations.push(created);
      return jsonResponse(201, { reservation: created });
    }

    if (
      method === 'POST' &&
      pathname.startsWith('/api/reservations/') &&
      pathname.endsWith('/cancel')
    ) {
      const resId = decodeURIComponent(
        pathname.slice('/api/reservations/'.length, -'/cancel'.length)
      );
      const target = reservations.find((r) => r.id === resId);
      if (!target) return jsonResponse(404, { error: 'Reservation not found' });
      target.status = 'cancelled';
      return jsonResponse(200, { reservation: target });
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

    if (method === 'GET' && pathname === '/api/staff/rooms') {
      return jsonResponse(200, { rooms: roomUnits, count: roomUnits.length });
    }

    if (method === 'GET' && pathname === '/api/staff/reservations') {
      return jsonResponse(200, { reservations });
    }

    if (
      method === 'POST' &&
      pathname.startsWith('/api/staff/reservations/') &&
      pathname.endsWith('/check-in')
    ) {
      const resId = decodeURIComponent(
        pathname.slice('/api/staff/reservations/'.length, -'/check-in'.length)
      );
      const unitId = body?.room_unit_id || body?.room_id;
      const unit = roomUnits.find((u) => u._id === unitId);
      if (unit) {
        unit.occupancy = 'occupied';
        unit.cleanliness = 'dirty';
        unit.guest_name = resId;
      }
      checkIns.push({ reservation_id: resId, room_unit_id: unitId });
      return jsonResponse(200, {
        reservation: { id: resId, status: 'checked_in', room_unit_id: unitId },
      });
    }

    if (
      method === 'POST' &&
      pathname.startsWith('/api/staff/reservations/') &&
      pathname.endsWith('/check-out')
    ) {
      const resId = decodeURIComponent(
        pathname.slice('/api/staff/reservations/'.length, -'/check-out'.length)
      );
      const unitId = body?.room_unit_id || body?.room_id;
      const unit = roomUnits.find((u) => u._id === unitId);
      if (unit) {
        unit.occupancy = 'vacant';
        unit.guest_name = '';
        if (unit.cleanliness !== 'cleaning') unit.cleanliness = 'dirty';
      }
      const res = reservations.find((r) => r.id === resId);
      if (res) res.status = 'checked_out';
      return jsonResponse(200, {
        reservation: { id: resId, status: 'checked_out' },
      });
    }

    if (method === 'GET' && pathname === '/api/housekeeping/rooms') {
      const status = parsedUrl.searchParams.get('status') || 'needs_cleaning';
      let list = roomUnits;
      if (status === 'needs_cleaning') {
        list = roomUnits.filter((u) => u.cleanliness === 'dirty');
      } else if (status === 'cleaning') {
        list = roomUnits.filter((u) => u.cleanliness === 'cleaning');
      }
      return jsonResponse(200, { rooms: list, count: list.length });
    }

    if (
      method === 'POST' &&
      pathname.startsWith('/api/housekeeping/rooms/') &&
      pathname.endsWith('/start')
    ) {
      const roomId = decodeURIComponent(
        pathname.slice('/api/housekeeping/rooms/'.length, -'/start'.length)
      );
      const unit = roomUnits.find((u) => u._id === roomId);
      if (!unit) return jsonResponse(404, { error: 'Room not found' });
      unit.cleanliness = 'cleaning';
      return jsonResponse(200, { room: unit });
    }

    if (
      method === 'POST' &&
      pathname.startsWith('/api/housekeeping/rooms/') &&
      pathname.endsWith('/finish')
    ) {
      const roomId = decodeURIComponent(
        pathname.slice('/api/housekeeping/rooms/'.length, -'/finish'.length)
      );
      const unit = roomUnits.find((u) => u._id === roomId);
      if (!unit) return jsonResponse(404, { error: 'Room not found' });
      unit.cleanliness = unit.occupancy === 'occupied' ? 'dirty' : 'clean';
      return jsonResponse(200, { room: unit });
    }

    if (method === 'GET' && pathname === '/api/admin/staff') {
      return jsonResponse(200, { staff: staffMembers });
    }

    if (method === 'GET' && pathname === '/api/admin/payroll') {
      return jsonResponse(200, { payouts });
    }

    if (method === 'POST' && pathname === '/api/admin/payroll/run') {
      const batch = staffMembers.map((m) => ({
        user_id: m.id,
        amount_cents: m.hourly_rate * m.hours_worked * 100,
      }));
      payouts.push(...batch);
      const totalCents = batch.reduce((sum, p) => sum + p.amount_cents, 0);
      return jsonResponse(201, { payouts: batch, total_cents: totalCents });
    }

    return jsonResponse(404, {
      error: `Unmocked endpoint: ${method} ${pathname}`,
    });
  });

  globalThis.fetch = fetchMock;

  return {
    fetchMock,
    users,
    rooms,
    roomUnits,
    reservations,
    paymentCards,
    checkIns,
    payouts,
  };
}
