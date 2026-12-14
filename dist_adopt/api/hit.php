<?php
// Cookie-free visit counter (same design as AltMountain's). Stores the page, referring site, device type, browser family
// and a daily anonymous visitor code. No IP address or cookie is stored; the visitor code is a one-way hash that changes daily.
// (One exception, at the bottom: the network range of visits that fit the scraper's disguise.)
// e=0: page loaded. e=1: the visitor scrolled, clicked, touched or typed (a person, not a program) -> separate "people" log.
require __DIR__ . '/_lib.php';
header('Cache-Control: no-store'); header('X-Robots-Tag: noindex');
if ($_SERVER['REQUEST_METHOD'] !== 'POST') { http_response_code(204); exit; }
$ua = $_SERVER['HTTP_USER_AGENT'] ?? '';
if ($ua === '' || preg_match('/bot|crawl|spider|slurp|preview|headless|lighthouse|monitor|curl|wget|python|scrapy|facebookexternalhit|bingpreview/i', $ua)) { http_response_code(204); exit; }
$in = json_decode(substr((string)file_get_contents('php://input'), 0, 2000), true);
if (!is_array($in)) { http_response_code(204); exit; }
$site = sdo_site();
$path = substr(preg_replace('/[^\w\/.\-%~]/', '', parse_url((string)($in['p'] ?? '/'), PHP_URL_PATH) ?: '/'), 0, 200);
$ref = preg_replace('/^www\./', '', strtolower((string)parse_url((string)($in['r'] ?? ''), PHP_URL_HOST)));
if (in_array($ref, ['shelterdayout.com', 'shelteradoption.com'], true) && $ref === strtolower(preg_replace('/^www\./', '', (string)($_SERVER['HTTP_HOST'] ?? '')))) $ref = '';
$ref = substr(preg_replace('/[^a-z0-9.\-]/', '', $ref), 0, 80);
$dev = ((int)($in['w'] ?? 0)) > 0 && ((int)$in['w']) < 760 ? 'm' : 'd';
$tz = new DateTimeZone('America/Denver');
$day = (new DateTime('now', $tz))->format('Y-m-d');          // files by Denver day
$vid = substr(hash('sha256', $day . '|' . sdo_secret() . '|' . ($_SERVER['REMOTE_ADDR'] ?? '') . '|' . $ua), 0, 12);
$os = preg_match('/Windows/', $ua) ? 'Windows' : (preg_match('/iPhone|iPad/', $ua) ? 'iOS' : (preg_match('/Android/', $ua) ? 'Android' : (preg_match('/Macintosh/', $ua) ? 'Mac' : (preg_match('/CrOS/', $ua) ? 'ChromeOS' : (preg_match('/Linux|X11/', $ua) ? 'Linux' : 'other')))));
$br = preg_match('/Edg\//', $ua) ? 'Edge' : (preg_match('/Firefox\//', $ua) ? 'Firefox' : (preg_match('/Chrome\//', $ua) ? 'Chrome' : (preg_match('/Safari\//', $ua) ? 'Safari' : 'other')));
// Click-through to a shelter's own site, phone or email (o = the link clicked). Counted separately.
if (!empty($in['o'])) {
    $o = substr(preg_replace('/[\s\t]+/', '', (string)$in['o']), 0, 300);
    $ol = strtolower($o);
    // Clicks on the online-vet link (Find a Vet pages) are kept apart from shelter click-throughs, so they never count as shelter impact.
    if (preg_match('#^https?://(www\.)?vetster\.com#', $ol)) {
        $dir = sdo_private() . "/clicks_onlinevet/$site";
        if (!is_dir($dir)) @mkdir($dir, 0700, true);
        file_put_contents("$dir/$day.log", (new DateTime('now', $tz))->format('H:i:s') . "\t$vid\t$path\tonlinevet\tvetster.com\n", FILE_APPEND | LOCK_EX);
        http_response_code(204); exit;
    }
    // Clicks on the pet-insurance guide link (added Nov 30, 2026) are also kept apart from shelter impact.
    if (preg_match('#^https?://(www\.)?petinsurancedatabase\.com#', $ol)) {
        $dir = sdo_private() . "/clicks_insurance/$site";
        if (!is_dir($dir)) @mkdir($dir, 0700, true);
        file_put_contents("$dir/$day.log", (new DateTime('now', $tz))->format('H:i:s') . "\t$vid\t$path\tinsurance\tpetinsurancedatabase.com\n", FILE_APPEND | LOCK_EX);
        http_response_code(204); exit;
    }
    $type = str_starts_with($ol, 'mailto:') ? 'email' : (str_starts_with($ol, 'tel:') ? 'phone'
        : (preg_match('/event|calendar|special/', $ol) ? 'events'
        : (preg_match('/program|volunteer|foster|day-?out|field-?trip|outing|sleepover|adventure|borrow|lounge|cafe/', $ol) ? 'program'
        : (preg_match('/adopt|animals|available|pets|dogs|cats/', $ol) ? 'adopt' : 'website'))));
    if ($type === 'email' || $type === 'phone') $o = $type;   // never store a phone number or address
    $dir = sdo_private() . "/clicks/$site";
    if (!is_dir($dir)) @mkdir($dir, 0700, true);
    $t = (new DateTime('now', $tz))->format('H:i:s');
    file_put_contents("$dir/$day.log", "$t\t$vid\t$path\t$type\t$o\n", FILE_APPEND | LOCK_EX);
    http_response_code(204); exit;
}
$sub = empty($in['e']) ? 'hits' : 'hits_people';
$dir = sdo_private() . "/$sub/$site";
if (!is_dir($dir)) @mkdir($dir, 0700, true);
$t = (new DateTime('now', $tz))->format('H:i:s');
// $src: a one-way code for the network address alone (changes daily, the address itself is never stored). One program
// pretending to be many different browsers shows up as one $src with many visitor codes, which is how scrapers are caught.
$src = substr(hash('sha256', $day . '|src|' . sdo_secret() . '|' . ($_SERVER['REMOTE_ADDR'] ?? '')), 0, 10);
file_put_contents("$dir/$day.log", "$t\t$vid\t$path\t$ref\t$dev\t$br $os\t$src\n", FILE_APPEND | LOCK_EX);
// Scraper watch (Dec 7 2026; the owner asked for the directory-copying scraper to be identified and blocked). For a page load
// that fits the scraper's disguise (desktop Chrome on Linux arriving with no referring page) we note the NETWORK RANGE it came
// from: the first three numbers of an IPv4 address or the first three groups of an IPv6 one, never the full address. The
// privacy pages say so. Real visitors on other systems are never noted. Files older than 14 days are deleted.
if ($sub === 'hits' && $ref === '' && $dev === 'd' && "$br $os" === 'Chrome Linux') {
    $ip = (string)($_SERVER['REMOTE_ADDR'] ?? '');
    $net = strpos($ip, ':') !== false ? implode(':', array_slice(explode(':', $ip), 0, 3)) : implode('.', array_slice(explode('.', $ip), 0, 3));
    if ($net !== '') {
        $nd = sdo_private() . "/scraper_nets/$site";
        if (!is_dir($nd)) @mkdir($nd, 0700, true);
        file_put_contents("$nd/$day.log", "$net\t" . (preg_match('/Chrome\/(\d+)/', $ua, $mm) ? $mm[1] : '') . "\n", FILE_APPEND | LOCK_EX);
        if (mt_rand(1, 200) === 1) foreach (glob("$nd/*.log") ?: [] as $f) if (filemtime($f) < time() - 14 * 86400) @unlink($f);
    }
}
http_response_code(204);
