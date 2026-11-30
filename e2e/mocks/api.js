import { readFileSync } from 'node:fs';

// Fake backend for @mocked scenarios until the real API exists.
// Data comes from the DB seed, so the mocks and the seed stay aligned.
// Response shapes follow frontend/src/shared/api.js; update them here once
// contracts/openapi.yaml is defined.
const seed = (name) =>
  JSON.parse(readFileSync(new URL(`../../backend/src/db/seed_data/${name}.json`, import.meta.url)));

export const SEED_USERS = seed('users');
export const SEED_ROOMS = seed('room_types');

const json = (route, status, body) =>
  route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });

const publicUser = ({ password, test_id, ...user }) => user;

export async function mockApi(page) {
  const users = SEED_USERS.map((user) => ({ ...user }));

  await page.route('**/health', (route) => json(route, 200, { status: 'ok' }));

  await page.route('**/api/**', (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const body = request.postDataJSON() ?? {};
    const key = `${request.method()} ${pathname}`;

    if (key === 'POST /api/auth/login') {
      const user = users.find(
        (u) => u.email === body.email.toLowerCase() && u.password === body.password,
      );
      return user
        ? json(route, 200, { token: `mock-token-${user.email}`, user: publicUser(user) })
        : json(route, 401, { error: 'Invalid email or password' });
    }

    if (key === 'POST /api/auth/register') {
      const email = body.email.toLowerCase();
      if (users.some((u) => u.email === email)) {
        return json(route, 409, { error: 'email already registered' });
      }
      users.push({ ...body, email, role: 'user' });
      return json(route, 201, { user: publicUser(users.at(-1)) });
    }

    if (key === 'POST /api/auth/logout') return json(route, 200, {});

    if (key === 'GET /api/rooms') return json(route, 200, { rooms: SEED_ROOMS });

    const detail = pathname.match(/^\/api\/rooms\/([^/]+)$/);
    if (request.method() === 'GET' && detail) {
      const room = SEED_ROOMS.find((r) => r._id === decodeURIComponent(detail[1]));
      return room ? json(route, 200, room) : json(route, 404, { error: 'Room not found' });
    }

    return json(route, 501, { error: `Not mocked: ${key}` });
  });
}
