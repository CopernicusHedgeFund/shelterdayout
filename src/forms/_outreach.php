<?php
// Automatic outreach (runs with Ward's laptop off).
// outreach_tick() is called once an hour by api/inbox.php (op=pull, kicked by the hourly relay). On weekdays
// during US working hours it sends a few emails per tick, never more than the daily caps:
//   1) shelters: "you're listed free, please add our badge, reply with any fixes" (at most once a year per address;
//      never again once the shelter's own website sends us visitors, i.e. it links to us)
//   2) press: local pitches written by the weekly press task (data/outreach/press_queue.json)
// Lists come from the build (forms/_outreach_list.php, forms/_press_queue.php). What was sent is kept in
// sdo_private/outreach_state.json. Opt-outs (optouts.txt, also fed by bounces and "stop" replies) are never emailed.
require_once dirname(__DIR__) . '/api/_lib.php';
require_once __DIR__ . '/_email.php';

const OUTREACH_PER_TICK = 5;
const OUTREACH_SHELTERS_PER_DAY = 40;
const OUTREACH_PRESS_PER_DAY = 15;
const OUTREACH_RESCUES_PER_DAY = 30;   // petrescuenearme.com "you're listed" notes (Ward, Dec 15 2026: slow)
const OUTREACH_RESCUES_PER_TICK = 4;
const OUTREACH_REPEAT_DAYS = 365;   // a shelter that hasn't added the badge gets one friendly re-invite a year
const OUTREACH_SIGNOFF = "Philip \"Ward\" McKinley III\nFounder, Charity Good";

function outreach_state(): array { $j = json_decode((string)@file_get_contents(sdo_private() . '/outreach_state.json'), true); return is_array($j) ? $j : []; }
function outreach_save(array $s): void { @file_put_contents(sdo_private() . '/outreach_state.json', json_encode($s, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE), LOCK_EX); }
function outreach_log(string $s): void { @file_put_contents(sdo_private() . '/outreach.log', gmdate('c') . " $s\n", FILE_APPEND | LOCK_EX); }
function outreach_optouts(): array { return array_flip(array_map('strtolower', array_filter(array_map('trim', @file(sdo_private() . '/optouts.txt') ?: [])))); }
function outreach_load(string $file): array { $f = __DIR__ . '/' . $file; if (!is_file($f)) return []; define_once(); $x = include $f; return is_array($x) ? $x : []; }
function define_once(): void { if (!defined('SDO_OUTREACH')) define('SDO_OUTREACH', 1); }

// Websites that have sent us real visitors (from the people-hit logs of both sites), refreshed once a day.
function outreach_linking_hosts(): array {
    $f = sdo_private() . '/ref_hosts.json'; $c = json_decode((string)@file_get_contents($f), true);
    if (is_array($c) && ($c['day'] ?? '') === gmdate('Y-m-d')) return $c['hosts'];
    $hosts = is_array($c['hosts'] ?? null) ? $c['hosts'] : [];
    foreach (glob(sdo_private() . '/hits_people/*/*.log') ?: [] as $log) {
        if (filemtime($log) < time() - 3 * 86400 && !empty($c['full'])) continue;   // after the first full scan, only recent days
        foreach (file($log, FILE_IGNORE_NEW_LINES) ?: [] as $line) {
            $x = explode("\t", $line); $h = strtolower(preg_replace('/^www\./', '', $x[3] ?? ''));
            if ($h !== '') $hosts[$h] = 1;
        }
    }
    @file_put_contents($f, json_encode(['day' => gmdate('Y-m-d'), 'full' => 1, 'hosts' => $hosts]), LOCK_EX);
    return $hosts;
}

function outreach_unsub_url(string $email): string {
    $e = rtrim(strtr(base64_encode(strtolower($email)), '+/', '-_'), '=');
    return 'https://shelterdayout.com/api/optout.php?e=' . $e . '&k=' . substr(hash_hmac('sha256', strtolower($email), sdo_secret()), 0, 20);
}

function outreach_mail(string $to, string $subject, string $text, string $html, string $who = 'ShelterDayOut'): bool {
    $from = $who === 'PetRescueNearMe' ? 'hello@petrescuenearme.com' : 'hello@shelterdayout.com';   // the rescue site has its own address (Dec 15 2026)
    $b = 'sdo_' . bin2hex(random_bytes(8));
    $unsub = outreach_unsub_url($to);
    // The sender name holds a comma, so it MUST be in quotes: without them mail servers read the From line as two senders
    // and refuse the message (found Dec 16 2026: nearly every outreach email since Nov 30 had bounced for this reason).
    $headers = ["From: \"Ward McKinley, $who\" <$from>", 'Reply-To: ' . $from, 'MIME-Version: 1.0',
        'List-Unsubscribe: <' . $unsub . '>, <mailto:' . $from . '?subject=stop>', 'List-Unsubscribe-Post: List-Unsubscribe=One-Click',
        'Content-Type: multipart/alternative; boundary="' . $b . '"'];
    $body = "--$b\r\nContent-Type: text/plain; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n" . chunk_split(base64_encode($text))
          . "--$b\r\nContent-Type: text/html; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n" . chunk_split(base64_encode($html))
          . "--$b--\r\n";
    $subject = '=?UTF-8?B?' . base64_encode(str_replace(["\r", "\n"], ' ', $subject)) . '?=';
    if (!preg_match('/@(shelterdayout|shelteradoption|petrescuenearme)\.com/i', $to)) { $headers[] = 'Bcc: allmail@shelterdayout.com'; }   // Ward's copy of everything the sites send (Dec 23 2026)
    return @mail($to, $subject, $body, implode("\r\n", $headers), '-f' . $from);
}

function outreach_footer_text(string $to): string {
    return "\n\n--\nShelterDayOut.com and ShelterAdoption.com are free programs of Charity Good (charitygood.org), 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903.\n"
         . "We email shelters at most once a year. To stop, reply \"stop\" or use: " . outreach_unsub_url($to);
}
function outreach_footer_html(string $to): string {
    return '<p style="margin:26px 0 0;padding-top:14px;border-top:1px solid #eadfce;color:#8a8fa3;font-size:12px;line-height:1.5">'
        . 'ShelterDayOut.com and ShelterAdoption.com are free programs of <a href="https://charitygood.org" style="color:#8a8fa3">Charity Good</a>, 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903. '
        . 'We email shelters at most once a year. To stop, reply "stop" or <a href="' . sdo_h(outreach_unsub_url($to)) . '" style="color:#8a8fa3">unsubscribe here</a>.</p>';
}

// One shelter email. $s: slug, org, city, state, to, program (name or ""), open (bool: day-out program open to public/volunteers), events (count)
function outreach_shelter_email(array $s): array {
    $org = $s['org']; $slug = $s['slug']; $to = $s['to']; $again = !empty($s['again']);
    $dayout = "https://shelterdayout.com/listings/$slug/";
    $adopt = "https://shelteradoption.com/shelters/$slug/";
    $b1 = "https://shelterdayout.com/for-shelters/badge/?listing=$slug";
    $b2 = "https://shelteradoption.com/badge/?listing=$slug";
    $prog = $s['program'] && $s['open'];
    $subject = $again ? "A yearly hello from ShelterDayOut: a free badge for $org's website" : ($prog ? "Your {$s['program']} is featured on ShelterDayOut (free badge for your site)"
                     : "$org is listed free on ShelterAdoption and ShelterDayOut (free badge for your site)");
    $intro = $prog
        ? "Hi $org team,\n\nWe feature your {$s['program']} on ShelterDayOut.com, a free nonprofit directory that helps people find shelter day-out, field trip and sleepover programs near them. Your shelter is also listed on our sister site, ShelterAdoption.com, which helps people find adoptable pets and adoption events."
        : "Hi $org team,\n\nYour shelter is listed on ShelterAdoption.com and ShelterDayOut.com, two free nonprofit directories that help people find adoptable pets, adoption events and shelter day-out programs near them.";
    if ($again) $intro .= "\n\nWe check in once a year, in case things have changed on your end.";
    $ask = "Our one big ask: would you add our free badge to your shelter's website? It links straight to your own listing and helps more people in {$s['city']} find your animals. Open your badge page, click \"Copy code\", and paste it into your website (WordPress, Wix, Squarespace and most site builders have an HTML or embed block; there are step-by-step instructions on the page). It takes about 2 minutes, or forward the link to whoever runs your website. Your personal badge pages:\n"
         . "  ShelterDayOut badge: $b1\n  ShelterAdoption badge: $b2\n(Use either one, or both. Stuck? Reply and tell us your website platform and we'll walk you through it.)";
    $fix = "Your listings:\n  $dayout\n  $adopt\n\nIf anything is out of date (phone, email, hours, program details or events), just reply to this email and we'll fix it. "
         . ($prog ? "Want outing requests from people near you emailed straight to you? Reply \"claim\" and we'll set it up." : "If you ever start a day-out or sleepover program, reply and we'll feature it for free.");
    $close = "There's no cost, no sign-up and nothing to sell. Thank you for everything you do for the animals.\n\n" . OUTREACH_SIGNOFF;
    $text = "$intro\n\n$ask\n\n$fix\n\n$close" . outreach_footer_text($to);

    $p = fn($t) => '<p style="margin:0 0 14px;color:#2b2d42;font-size:15px;line-height:1.55">' . nl2br(sdo_linkify($t)) . '</p>';
    $btn = fn($label, $url, $bg) => '<a href="' . sdo_h($url) . '" style="display:inline-block;margin:6px 8px 6px 0;padding:12px 20px;border-radius:999px;font-weight:700;font-size:15px;text-decoration:none;background:' . $bg . ';color:#ffffff">' . sdo_h($label) . '</a>';
    $html = '<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="margin:0;padding:0;background:#fffaf2;font-family:Helvetica,Arial,sans-serif">'
        . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#fffaf2"><tr><td align="center" style="padding:24px 12px">'
        . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border:2px solid #eadfce;border-radius:18px"><tr><td style="padding:26px">'
        . $p($intro)
        // the badge is the headline ask
        . '<div style="margin:20px 0;padding:20px;background:#fff8ec;border:2px dashed #ffd166;border-radius:14px;text-align:center">'
        . '<div style="font-size:20px;font-weight:800;color:#2b2d42;margin-bottom:6px">Our one big ask: add our free badge to your website</div>'
        . '<div style="font-size:15px;color:#5c6178;line-height:1.5;margin-bottom:14px">It links straight to your own listing and helps more people in ' . sdo_h($s['city']) . ' find your animals.</div>'
        . '<a href="' . sdo_h($b1) . '"><img src="https://shelterdayout.com/assets/email/badge.png" width="240" height="64" alt="Find us on ShelterDayOut" style="border:0;margin:4px"></a>'
        . '<a href="' . sdo_h($b2) . '"><img src="https://shelterdayout.com/assets/email/badge_adopt.png" width="240" height="64" alt="Adopt from us on ShelterAdoption" style="border:0;margin:4px"></a><br>'
        . $btn('Get your ShelterDayOut badge', $b1, '#ff7a59') . $btn('Get your ShelterAdoption badge', $b2, '#2a9d8f')
        . '<div style="text-align:left;font-size:14px;color:#2b2d42;line-height:1.55;margin:14px auto 0;max-width:460px"><b>How to add it (about 2 minutes):</b><br>1. Click a button above to open your badge page.<br>2. Click <b>"Copy code"</b>.<br>3. Paste it into your website: WordPress, Wix, Squarespace and most site builders have an <b>HTML or embed block</b>. Step-by-step instructions are on the page.<br>Don\'t manage your website? Forward this email to whoever does.</div>'
        . '<div style="font-size:13px;color:#8a8fa3;margin-top:10px">Use either one, or both. Stuck? Reply with your website platform and we\'ll help.</div></div>'
        . $p($fix) . $p($close) . outreach_footer_html($to)
        . '</td></tr></table></td></tr></table></body></html>';
    return [$subject, $text, $html];
}

// One rescue email (petrescuenearme.com). $s: slug, org, city, state, to. No badge page on that site (its pages are
// frozen), so the link code is given in the email itself.
function outreach_rescue_email(array $s): array {
    $org = $s['org']; $to = $s['to'];
    $page = "https://petrescuenearme.com/rescue/{$s['slug']}/";
    $where = trim(($s['city'] !== '' ? $s['city'] . ', ' : '') . $s['state']);
    $subject = "$org is listed free on PetRescueNearMe";
    $intro = "Hi $org team,\n\nYour rescue has a free page on PetRescueNearMe.com, a new nonprofit directory that helps people find dog and cat rescue groups near them and reach the rescue directly to adopt, foster or volunteer.\n\nYour page:\n  $page";
    $fix = "We wrote it from what your own website says, and we would like it to be right. If anything is wrong or out of date (how to adopt, fees, the animals you take, your contact details), just reply to this email and we will fix it. If you would rather not be listed, reply and we will take the page down.";
    $ask = "One small ask: if you find the page useful, a link to it from your website helps people" . ($where !== '' ? " in $where" : '') . " find you. You can paste this into any page, or forward this email to whoever looks after your website:\n\n  <a href=\"$page\">Find us on PetRescueNearMe</a>";
    $close = "It costs you nothing and there is no sign-up. We send adopters straight to you and never take applications or fees ourselves. Thank you for the work you do for the animals.\n\n" . OUTREACH_SIGNOFF;
    $foot_t = "\n\n--\nPetRescueNearMe.com is a free program of Charity Good (charitygood.org), 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903.\n"
            . "We email a rescue at most once a year. To stop, reply \"stop\" or use: " . outreach_unsub_url($to);
    $text = "$intro\n\n$fix\n\n$ask\n\n$close" . $foot_t;
    $p = fn($t) => '<p style="margin:0 0 14px;color:#2b2d42;font-size:15px;line-height:1.55">' . nl2br(sdo_linkify($t)) . '</p>';
    $html = '<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="margin:0;padding:0;background:#f3faf7;font-family:Helvetica,Arial,sans-serif">'
        . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3faf7"><tr><td align="center" style="padding:24px 12px">'
        . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border:2px solid #d5ebe3;border-radius:18px"><tr><td style="padding:26px">'
        . $p("Hi $org team,\n\nYour rescue has a free page on PetRescueNearMe.com, a new nonprofit directory that helps people find dog and cat rescue groups near them and reach the rescue directly to adopt, foster or volunteer.")
        . '<p style="margin:0 0 18px;text-align:center"><a href="' . sdo_h($page) . '" style="display:inline-block;padding:13px 24px;border-radius:999px;font-weight:700;font-size:16px;text-decoration:none;background:#2a9d8f;color:#ffffff">See your page</a></p>'
        . $p($fix)
        . '<div style="margin:18px 0;padding:16px 18px;background:#f3faf7;border:2px dashed #9fd1c2;border-radius:14px">'
        . '<div style="font-size:16px;font-weight:800;color:#2b2d42;margin-bottom:6px">One small ask: link to your page</div>'
        . '<div style="font-size:14px;color:#2b2d42;line-height:1.55">If you find the page useful, a link from your website helps people' . ($where !== '' ? ' in ' . sdo_h($where) : '') . ' find you. Paste this into any page, or forward this email to whoever looks after your website:</div>'
        . '<pre style="white-space:pre-wrap;word-break:break-all;background:#ffffff;border:1px solid #d5ebe3;border-radius:8px;padding:10px;font-size:13px;color:#2b2d42;margin:10px 0 0">' . sdo_h('<a href="' . $page . '">Find us on PetRescueNearMe</a>') . '</pre></div>'
        . $p($close)
        . '<p style="margin:26px 0 0;padding-top:14px;border-top:1px solid #d5ebe3;color:#8a8fa3;font-size:12px;line-height:1.5">PetRescueNearMe.com is a free program of <a href="https://charitygood.org" style="color:#8a8fa3">Charity Good</a>, 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903. '
        . 'We email a rescue at most once a year. To stop, reply "stop" or <a href="' . sdo_h(outreach_unsub_url($to)) . '" style="color:#8a8fa3">unsubscribe here</a>.</p>'
        . '</td></tr></table></td></tr></table></body></html>';
    return [$subject, $text, $html];
}

function outreach_in_window(): bool {
    $now = new DateTime('now', new DateTimeZone('America/Denver'));
    $dow = (int)$now->format('N'); $h = (int)$now->format('G');
    return $dow <= 5 && $h >= 7 && $h <= 15;   // weekdays, 7am-3pm Mountain (9am-5pm Eastern)
}

/** Addresses and domains that have written to us (from the inbox log), so nobody who replied gets a follow-up. */
function outreach_replied(): array {
    $out = [];
    foreach (@file(sdo_private() . '/inbox.log', FILE_IGNORE_NEW_LINES) ?: [] as $ln) {
        if (preg_match('/ queued \S+ from ([\w.+-]+@([\w.-]+))/', $ln, $m)) { $out[strtolower($m[1])] = 1; $out['@' . strtolower($m[2])] = 1; }
    }
    return $out;
}

/**
 * One-time repair (Dec 16 2026). From Nov 30 to Dec 16 the outreach sender line had a bare comma and mail servers refused
 * nearly every email; each refusal was filed as a bounce and the address was put on the do-not-email list. This takes those
 * addresses back off the list and forgets that we "emailed" them, so they are sent again at the normal daily pace.
 * People who asked to stop (by reply or by the unsubscribe link) stay on the list. Runs once; logs counts only.
 */
function outreach_repair_dec16(): void {
    $p = sdo_private(); $mark = $p . '/outreach_repair_dec16.json';
    if (is_file($mark)) return;
    $bounced = []; $asked = [];
    foreach (@file($p . '/inbox.log', FILE_IGNORE_NEW_LINES) ?: [] as $ln) {
        if (!preg_match('/^(\S{25}) optout (\S+) \((\w+)\)/', $ln, $m)) continue;
        $e = strtolower($m[2]);
        if ($m[3] !== 'bounce') { $asked[$e] = 1; continue; }
        if ($m[1] >= '2026-11-30T00:00:00+00:00' && $m[1] < '2026-12-16T15:39:00+00:00') $bounced[$e] = 1;
    }
    foreach (@file($p . '/outreach.log', FILE_IGNORE_NEW_LINES) ?: [] as $ln)
        if (preg_match('/ optout via link (\S+)/', $ln, $m)) $asked[strtolower($m[1])] = 1;
    $bounced = array_diff_key($bounced, $asked);
    @copy($p . '/optouts.txt', $p . '/optouts.bak_dec16.txt'); @copy($p . '/outreach_state.json', $p . '/outreach_state.bak_dec16.json');
    $have = array_values(array_filter(array_map('trim', @file($p . '/optouts.txt') ?: [])));
    $keep = array_values(array_filter($have, fn($e) => !isset($bounced[strtolower($e)])));
    @file_put_contents($p . '/optouts.txt', $keep ? implode("\n", $keep) . "\n" : '', LOCK_EX);
    $st = outreach_state(); $n = ['emails' => 0, 'shelters' => 0, 'rescues' => 0, 'press' => 0];
    foreach (array_keys($st['emails'] ?? []) as $e) if (isset($bounced[strtolower($e)])) { unset($st['emails'][$e]); $n['emails']++; }
    foreach (outreach_load('_outreach_list.php') as $s) { $to = strtolower(trim($s['to'] ?? '')); if (isset($bounced[$to]) && isset($st['shelters'][$s['slug']])) { unset($st['shelters'][$s['slug']]); $n['shelters']++; } }
    foreach (outreach_load('_outreach_rescue_list.php') as $s) { $to = strtolower(trim($s['to'] ?? '')); if (isset($bounced[$to]) && isset($st['rescues'][$s['slug']])) { unset($st['rescues'][$s['slug']]); $n['rescues']++; } }
    foreach (outreach_load('_press_queue.php') as $q) { $to = strtolower(trim($q['to'] ?? '')); $id = (string)($q['id'] ?? ''); if ($id !== '' && isset($bounced[$to]) && isset($st['press'][$id])) { unset($st['press'][$id], $st['press_fu'][$id]); $n['press']++; } }
    outreach_save($st);
    $res = ['when' => gmdate('c'), 'bounced_addresses' => count($bounced), 'kept_because_they_asked' => count($asked), 'taken_off_do_not_email' => count($have) - count($keep), 'left_on_do_not_email' => count($keep), 'to_send_again' => $n];
    @file_put_contents($mark, json_encode($res), LOCK_EX);
    outreach_log('repair dec16 ' . json_encode($res));
}

function outreach_tick(): array {
    if (!outreach_in_window()) return ['window' => false];
    $lock = @fopen(sdo_private() . '/outreach.lock', 'c'); if (!$lock || !flock($lock, LOCK_EX | LOCK_NB)) return ['busy' => true];
    try { outreach_repair_dec16(); } catch (Throwable $e) { outreach_log('repair error: ' . $e->getMessage()); }
    $st = outreach_state(); $day = gmdate('Y-m-d');
    $st += ['emails' => [], 'shelters' => [], 'press' => [], 'days' => []];
    $st['days'][$day] = ($st['days'][$day] ?? []) + ['s' => 0, 'p' => 0];
    $out = $st['days'][$day]; $opt = outreach_optouts(); $sent = 0; $fail = 0;
    // shelters
    $list = outreach_load('_outreach_list.php'); $linking = outreach_linking_hosts();
    $cut = gmdate('Y-m-d', time() - OUTREACH_REPEAT_DAYS * 86400);
    // first-time invites go before yearly re-invites
    usort($list, fn($a, $b) => (int)isset($st['shelters'][$a['slug']]) <=> (int)isset($st['shelters'][$b['slug']]));
    foreach ($list as $s) {
        if ($sent >= OUTREACH_PER_TICK || $st['days'][$day]['s'] >= OUTREACH_SHELTERS_PER_DAY) break;
        $to = strtolower(trim($s['to'] ?? ''));
        if ($to === '' || !filter_var($to, FILTER_VALIDATE_EMAIL) || isset($opt[$to])) continue;
        if (($s['host'] ?? '') !== '' && isset($linking[$s['host']])) continue;        // already links to us
        $last = max($st['emails'][$to] ?? '', $st['shelters'][$s['slug']] ?? '');
        if ($last !== '' && $last > $cut) continue;                                     // emailed within the year
        [$subj, $text, $html] = outreach_shelter_email($s + ['to' => $to, 'again' => $last !== '']);
        if (outreach_mail($to, $subj, $text, $html)) {
            $st['emails'][$to] = $day; $st['shelters'][$s['slug']] = $day; $st['days'][$day]['s']++; $sent++;
            outreach_log("shelter {$s['slug']} -> $to");
        } else { $fail++; outreach_log("FAILED shelter {$s['slug']}"); if ($fail >= 3) break; }
    }
    // rescues (petrescuenearme.com): one "you're listed" note each, fullest pages first, never twice within a year,
    // never to an address the shelter emails already reached this year, never to a rescue whose site already links to us
    $st += ['rescues' => []]; $st['days'][$day] += ['r' => 0]; $rs = 0;
    foreach (outreach_load('_outreach_rescue_list.php') as $s) {
        if ($rs >= OUTREACH_RESCUES_PER_TICK || $st['days'][$day]['r'] >= OUTREACH_RESCUES_PER_DAY) break;
        $to = strtolower(trim($s['to'] ?? ''));
        if ($to === '' || !filter_var($to, FILTER_VALIDATE_EMAIL) || isset($opt[$to]) || isset($st['rescues'][$s['slug']])) continue;
        if (($s['host'] ?? '') !== '' && isset($linking[$s['host']])) continue;
        if (($st['emails'][$to] ?? '') > $cut) continue;
        [$subj, $text, $html] = outreach_rescue_email($s + ['to' => $to]);
        if (outreach_mail($to, $subj, $text, $html, 'PetRescueNearMe')) {
            $st['emails'][$to] = $day; $st['rescues'][$s['slug']] = $day; $st['days'][$day]['r']++; $rs++;
            outreach_log("rescue {$s['slug']} -> $to");
        } else { $fail++; outreach_log("FAILED rescue {$s['slug']}"); if ($fail >= 3) break; }
    }
    // press (pitches written by the weekly press task; each id once)
    foreach (outreach_load('_press_queue.php') as $p) {
        if ($sent >= OUTREACH_PER_TICK + 2 || $st['days'][$day]['p'] >= OUTREACH_PRESS_PER_DAY) break;
        $id = (string)($p['id'] ?? ''); $to = strtolower(trim($p['to'] ?? ''));
        if ($id === '' || isset($st['press'][$id]) || !filter_var($to, FILTER_VALIDATE_EMAIL) || isset($opt[$to])) continue;
        $text = rtrim((string)$p['body']) . outreach_footer_text($to);
        $html = '<div style="font-family:Helvetica,Arial,sans-serif;font-size:15px;line-height:1.55;color:#2b2d42;max-width:640px">' . nl2br(sdo_linkify(rtrim((string)$p['body']))) . outreach_footer_html($to) . '</div>';
        if (outreach_mail($to, (string)$p['subject'], $text, $html)) {
            $st['press'][$id] = $day; $st['days'][$day]['p']++; $sent++; outreach_log("press $id -> $to");
        } else { outreach_log("FAILED press $id"); }
    }
    // one short follow-up, 7 to 21 days after a pitch, only to outlets that have not written back (Ward, Dec 3, 2026)
    $st += ['press_fu' => []]; $replied = outreach_replied();
    foreach (outreach_load('_press_queue.php') as $p) {
        if ($sent >= OUTREACH_PER_TICK + 2 || $st['days'][$day]['p'] >= OUTREACH_PRESS_PER_DAY) break;
        $id = (string)($p['id'] ?? ''); $to = strtolower(trim($p['to'] ?? ''));
        $when = $st['press'][$id] ?? '';
        if ($id === '' || $when === '' || isset($st['press_fu'][$id]) || !filter_var($to, FILTER_VALIDATE_EMAIL) || isset($opt[$to])) continue;
        $age = (int)floor((strtotime($day) - strtotime($when)) / 86400);
        if ($age < 7 || $age > 21) continue;
        $dom = substr(strrchr($to, '@'), 1);
        if (isset($replied[$to]) || (!in_array($dom, ['gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com', 'aol.com', 'icloud.com'], true) && isset($replied['@' . $dom]))) { $st['press_fu'][$id] = 'replied'; continue; }
        $city = (string)($p['city'] ?? ''); $state = (string)($p['state'] ?? '');
        $page = 'https://shelterdayout.com/cities/' . trim(preg_replace('/[^a-z0-9]+/', '-', strtolower(str_replace('&', ' and ', $city . ' ' . $state))), '-') . '/';
        $body = "Hello again,\n\nA quick follow-up on the story idea I sent last week about " . ($city !== '' ? $city . ' ' : 'local ') . "shelters that let people take a dog out for the day. "
              . "In case it's useful, every local program and how to sign up is listed at " . $page . ", and upcoming adoption events are at https://shelteradoption.com/events/.\n\n"
              . "Happy to share local numbers or the shelters' contacts if you'd like to look into it. If it's not a fit, there's no need to reply, and I won't follow up again.\n\n"
              . "Philip \"Ward\" McKinley III\nFounder, Charity Good (charitygood.org)\nhello@shelterdayout.com";
        $text = $body . outreach_footer_text($to);
        $html = '<div style="font-family:Helvetica,Arial,sans-serif;font-size:15px;line-height:1.55;color:#2b2d42;max-width:640px">' . nl2br(sdo_linkify($body)) . outreach_footer_html($to) . '</div>';
        if (outreach_mail($to, 'Re: ' . (string)$p['subject'], $text, $html)) {
            $st['press_fu'][$id] = $day; $st['days'][$day]['p']++; $sent++; outreach_log("press follow-up $id -> $to");
        } else { outreach_log("FAILED press follow-up $id"); }
    }
    foreach ($st['days'] as $k => $v) if ($k < gmdate('Y-m-d', time() - 400 * 86400)) unset($st['days'][$k]);
    outreach_save($st); flock($lock, LOCK_UN);
    return ['sent' => $sent];
}

// Aggregates only (no addresses), for the traffic/impact report.
function outreach_summary(): array {
    $st = outreach_state(); $linking = 0;
    try { $h = outreach_linking_hosts(); define_once(); foreach (outreach_load('_outreach_list.php') as $s) if (($s['host'] ?? '') !== '' && isset($h[$s['host']])) $linking++; } catch (Throwable $e) {}
    return ['shelters_emailed' => count($st['shelters'] ?? []), 'shelter_sites_linking_to_us' => $linking, 'press_pitches_sent' => count($st['press'] ?? []),
            'press_followups_sent' => count(array_filter($st['press_fu'] ?? [], fn($v) => $v !== 'replied')), 'press_outlets_replied' => count(array_filter($st['press_fu'] ?? [], fn($v) => $v === 'replied')),
            'rescues_emailed' => count($st['rescues'] ?? []),
            'repair_dec16' => json_decode((string)@file_get_contents(sdo_private() . '/outreach_repair_dec16.json'), true),
            'by_day' => array_map(fn($v) => ['shelters' => $v['s'] ?? 0, 'press' => $v['p'] ?? 0, 'rescues' => $v['r'] ?? 0], $st['days'] ?? [])];
}
