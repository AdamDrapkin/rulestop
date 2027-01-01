// The moon as it is: place, phase, share lit, height, direction, rise and set, from the date and the place only. No lookup.
// Method: the Astronomical Almanac's low-precision series for the moon (page D22, about 0.3 degrees) and Meeus, Astronomical
// Algorithms, chapters 15 and 48.
function moonPlace(ms) { // geocentric, in radians; dist in earth radii; the sun's longitude and place beside it
  var R = Math.PI / 180, n = ms / 86400000 + 2440587.5 - 2451545, T = n / 36525;
  var s = function (a, b) { return Math.sin((a + b * T) * R); }, c = function (a, b) { return Math.cos((a + b * T) * R); };
  var lon = (218.32 + 481267.881 * T + 6.29 * s(134.9, 477198.85) - 1.27 * s(259.2, -413335.38) + 0.66 * s(235.7, 890534.23) + 0.21 * s(269.9, 954397.70) - 0.19 * s(357.5, 35999.05) - 0.11 * s(186.6, 966404.05)) * R;
  var lat = (5.13 * s(93.3, 483202.03) + 0.28 * s(228.2, 960400.87) - 0.28 * s(318.3, 6003.18) - 0.17 * s(217.6, -407332.20)) * R;
  var par = 0.9508 + 0.0518 * c(134.9, 477198.85) + 0.0095 * c(259.2, -413335.38) + 0.0078 * c(235.7, 890534.23) + 0.0028 * c(269.9, 954397.70);
  var g = (357.528 + 0.9856003 * n) * R, sun = (280.460 + 0.9856474 * n + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * R, e = (23.439 - 0.0000004 * n) * R;
  var eq = function (l, b) { return { ra: Math.atan2(Math.sin(l) * Math.cos(e) - Math.tan(b) * Math.sin(e), Math.cos(l)), dec: Math.asin(Math.sin(b) * Math.cos(e) + Math.cos(b) * Math.sin(e) * Math.sin(l)) }; };
  return { n: n, lon: lon, lat: lat, par: par, dist: 1 / Math.sin(par * R), sun: sun, moon: eq(lon, lat), sunEq: eq(sun, 0) };
}
// how far the moon is round from the sun, in degrees: 0 new, 90 first quarter, 180 full, 270 last quarter
function moonElong(ms) { var p = moonPlace(ms); return ((p.lon - p.sun) * 180 / Math.PI % 360 + 360) % 360; }
function moonAt(ms, lat, lon) {
  var R = Math.PI / 180, p = moonPlace(ms), m = p.moon, s = p.sunEq;
  var H = (280.46061837 + 360.98564736629 * p.n + lon) * R - m.ra, f = lat * R;
  var alt = Math.asin(Math.sin(f) * Math.sin(m.dec) + Math.cos(f) * Math.cos(m.dec) * Math.cos(H));
  var az = (Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(f) - Math.tan(m.dec) * Math.cos(f)) / R + 180) % 360;
  var psi = Math.acos(Math.cos(p.lat) * Math.cos(p.lon - p.sun)), au = 23455; // the sun's distance in earth radii
  var i = Math.atan2(au * Math.sin(psi), p.dist - au * Math.cos(psi)), lit = (1 + Math.cos(i)) / 2;
  // the bright side's angle from north, less the angle between north and straight up: from straight up, anticlockwise
  var limb = Math.atan2(Math.cos(s.dec) * Math.sin(s.ra - m.ra), Math.sin(s.dec) * Math.cos(m.dec) - Math.cos(s.dec) * Math.sin(m.dec) * Math.cos(s.ra - m.ra));
  var q = Math.atan2(Math.sin(H), Math.tan(f) * Math.cos(m.dec) - Math.sin(m.dec) * Math.cos(H));
  var tilt = (((limb - q) / R) % 360 + 360) % 360, d = moonElong(ms), waxing = d < 180;
  var near = Math.round(d / 90) % 4, name = Math.abs(d - Math.round(d / 90) * 90) <= 6 ? ['New moon', 'First quarter', 'Full moon', 'Last quarter'][near] // within about half a day
    : (waxing ? 'Waxing ' : 'Waning ') + (d > 90 && d < 270 ? 'gibbous' : 'crescent');
  var h0 = 0.7275 * p.par - 0.567;
  return { alt: alt / R, az: az, lit: lit, waxing: waxing, name: name, tilt: tilt, over: alt / R - h0, up: alt / R > h0 };
}
function moonNext(ms, lat, lon) { // the next time it sets (or rises, when it is down now)
  var up = moonAt(ms, lat, lon).up;
  for (var t = ms + 600000; t <= ms + 3 * 86400000; t += 600000) {
    if (moonAt(t, lat, lon).up === up) continue;
    var lo = t - 600000, hi = t; while (hi - lo > 1000) { var mid = (lo + hi) / 2; if (moonAt(mid, lat, lon).up === up) lo = mid; else hi = mid; }
    return { kind: up ? 'set' : 'rise', ms: hi };
  }
  return null;
}
function nextPhase(ms, deg) { // the next time the moon is deg degrees round from the sun
  var left = function (t) { return ((deg - moonElong(t)) % 360 + 360) % 360; }, t = ms + left(ms) / 12.19 * 86400000;
  for (var i = 0; i < 6; i++) { var x = left(t); if (x > 180) x -= 360; t += x / 12.19 * 86400000; }
  return t;
}
function moonSay(ms, lat, lon, zone) { // the plain words under the pointer, in this browser's own time unless a zone is given
  var m = moonAt(ms, lat, lon), next = moonNext(ms, lat, lon), of = function (t, o) { if (zone) o.timeZone = zone; return new Intl.DateTimeFormat('en-US', o).format(t); };
  var dayNo = function (t) { var d = of(t, { year: 'numeric', month: 'numeric', day: 'numeric' }).split('/'); return Date.UTC(+d[2], d[0] - 1, +d[1]) / 86400000; };
  var near = nextPhase(ms - 2 * 86400000, 180), days = dayNo(near) - dayNo(ms); if (days < -1) days = dayNo(nextPhase(ms, 180)) - dayNo(ms); // one just past is still today's or last night's
  var full = days === -1 ? 'Full moon was yesterday.' : days === 0 ? 'Full moon today.' : days === 1 ? 'Full moon tomorrow.' : 'Full moon in ' + days + ' days.';
  var when = next ? (next.kind === 'set' ? ' Sets at ' : ' Rises at ') + of(next.ms, { hour: 'numeric', minute: '2-digit' }).replace(/\s([AP])M$/, function (x, a) { return ' ' + a.toLowerCase() + 'm'; }) + '.' : '';
  return m.name + ', ' + Math.round(m.lit * 100) + ' percent lit.' + when + ' ' + full;
}
function moonPath(lit, r) { // the lit part, bright side to the right: a half circle, and the edge of the shadow as a half ellipse
  var rx = Math.round(r * Math.abs(1 - 2 * lit) * 100) / 100;
  return 'M0 ' + -r + 'A' + r + ' ' + r + ' 0 0 1 0 ' + r + 'A' + rx + ' ' + r + ' 0 0 ' + (lit > 0.5 ? 1 : 0) + ' 0 ' + -r;
}
