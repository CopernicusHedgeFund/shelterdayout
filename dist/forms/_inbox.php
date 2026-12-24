<?php
// hello@shelterdayout.com inbox automation (works with Ward's laptop off).
// Mail arrives through a cPanel forwarder "Pipe to a Program" -> forms/_inbox_mail.php -> inbox_receive().
// The server itself handles: bounces (address suppressed from the monthly batch), out-of-office (filed),
// opt-outs ("stop", "unsubscribe", "remove us" -> optouts.txt + short confirmation), and mail loops.
// Everything else is queued in sdo_private/inbox_queue.json. GitHub workflow inbox.yml fetches the queue
// ENCRYPTED to the inbox task's public key (_inbox_task_pub.pem) and stores it on the public repo's inbox-data
// branch; the scheduled inbox task decrypts it, works the items (listing fixes, claims, new shelters, questions)
// and returns replies encrypted to this server's own key, which inbox.yml posts back here to be sent from hello@.
// No email text ever reaches GitHub unencrypted.
require_once dirname(__DIR__) . '/api/_lib.php';
require_once __DIR__ . '/_email.php';

const INBOX_OWN = ['hello@shelterdayout.com', 'hello@shelteradoption.com', 'hello@petrescuenearme.com'];

function inbox_log(string $s): void { @file_put_contents(sdo_private() . '/inbox.log', gmdate('c') . " $s\n", FILE_APPEND | LOCK_EX); }
function inbox_load(): array { $j = json_decode((string)@file_get_contents(sdo_private() . '/inbox_queue.json'), true); return is_array($j) ? $j : []; }
function inbox_save(array $q): void { @file_put_contents(sdo_private() . '/inbox_queue.json', json_encode($q, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE), LOCK_EX); }

function inbox_header(string $head, string $name): string {
    if (!preg_match('/^' . preg_quote($name, '/') . ':\s*(.*(?:\r?\n[ \t].*)*)/mi', $head, $m)) return '';
    $v = preg_replace('/\r?\n[ \t]+/', ' ', trim($m[1]));
    if (strpos($v, '=?') === false) return $v;
    if (function_exists('iconv_mime_decode')) return (string)@iconv_mime_decode($v, ICONV_MIME_DECODE_CONTINUE_ON_ERROR, 'UTF-8');
    if (function_exists('mb_decode_mimeheader')) return (string)@mb_decode_mimeheader($v);   // the mail pipe's PHP has no iconv (Dec 22 2026)
    return preg_replace_callback('/=\?([\w-]+)\?([BQ])\?([^?]*)\?=/i', fn($m) => inbox_to_utf8(strtoupper($m[2]) === 'B' ? (string)base64_decode($m[3]) : quoted_printable_decode(str_replace('_', ' ', $m[3])), $m[1]), $v);
}
/** Convert text to UTF-8 with whatever this PHP has. The command-line PHP that the mail pipe runs has no iconv, and calling it
 *  stopped every message written in another character set (common from Outlook and county mail systems) until Dec 20 2026. */
function inbox_to_utf8(string $s, string $cs): string {
    $cs = strtoupper(trim($cs));
    if ($cs === '' || $cs === 'UTF-8' || $cs === 'US-ASCII') return $s;
    if (function_exists('mb_convert_encoding')) { $r = @mb_convert_encoding($s, 'UTF-8', $cs); if (is_string($r) && $r !== '') return $r; }
    if (function_exists('iconv')) { $r = @iconv($cs, 'UTF-8//IGNORE', $s); if (is_string($r) && $r !== '') return $r; }
    if (in_array($cs, ['ISO-8859-1', 'LATIN1', 'WINDOWS-1252', 'CP1252'], true)) {
        $o = ''; $n = strlen($s);
        for ($i = 0; $i < $n; $i++) { $b = ord($s[$i]); $o .= $b < 128 ? $s[$i] : (chr(0xC0 | ($b >> 6)) . chr(0x80 | ($b & 0x3F))); }
        return $o;
    }
    return preg_replace('/[^\x09\x0A\x0D\x20-\x7E]/', '?', $s);
}
function inbox_decode(string $body, string $head): string {
    $enc = strtolower(inbox_header($head, 'Content-Transfer-Encoding'));
    if ($enc === 'base64') $body = (string)base64_decode(preg_replace('/\s+/', '', $body));
    elseif ($enc === 'quoted-printable') $body = quoted_printable_decode($body);
    if (preg_match('/charset="?([\w-]+)/i', inbox_header($head, 'Content-Type'), $c) && strtolower($c[1]) !== 'utf-8')
        $body = inbox_to_utf8($body, $c[1]);
    return $body;
}
// Returns [text, html] of the first readable parts.
function inbox_parts(string $head, string $body, int $depth = 0): array {
    $ct = inbox_header($head, 'Content-Type');
    if ($depth < 5 && preg_match('/multipart\/[a-z]+;.*boundary="?([^";]+)"?/is', $ct, $b)) {
        $text = $html = '';
        foreach (preg_split('/\r?\n--' . preg_quote($b[1], '/') . '(?:--)?\r?\n?/', $body) as $part) {
            $sp = preg_split('/\r?\n\r?\n/', $part, 2); if (count($sp) < 2) continue;
            [$t, $h] = inbox_parts($sp[0], $sp[1], $depth + 1);
            if ($text === '' && $t !== '') $text = $t; if ($html === '' && $h !== '') $html = $h;
        }
        return [$text, $html];
    }
    if (stripos($ct, 'text/html') !== false) return ['', inbox_decode($body, $head)];
    if ($ct === '' || stripos($ct, 'text/plain') !== false) return [inbox_decode($body, $head), ''];
    return ['', ''];
}
function inbox_new_text(string $t): string {
    // drop quoted history: "On ... wrote:", "-----Original Message-----", "From: ... Sent:", lines starting with ">"
    $t = str_replace("\r\n", "\n", $t);
    $t = preg_split('/\n(On .{5,200}wrote:|-{2,}\s*Original Message\s*-{2,}|From: .{1,200}\n(Sent|Date): |_{10,})/i', $t)[0];
    $t = implode("\n", array_filter(explode("\n", $t), fn($l) => !preg_match('/^\s*>/', $l)));
    return trim(preg_replace("/\n{3,}/", "\n\n", $t));
}
function inbox_optout_add(string $email, string $why): void {
    $email = strtolower(trim($email)); if ($email === '' || in_array($email, INBOX_OWN, true)) return;
    $f = sdo_private() . '/optouts.txt';
    $have = array_map('strtolower', array_map('trim', @file($f) ?: []));
    if (!in_array($email, $have, true)) @file_put_contents($f, "$email\n", FILE_APPEND | LOCK_EX);
    inbox_log("optout $email ($why)");
}

const INBOX_LOG_DOC = 'https://claude.ai/artifact/TfQjRC73cLpe6dLrWA1EeK';
const INBOX_LOG_NOTE = 'LOG (asked for by Ward, Dec 16 2026): after you handle this item, add one entry at the top of the "Entries" section of the private Claude Doc "Site inbox log" (' . INBOX_LOG_DOC . ') with the Claude Docs tools: date and time (Denver), which site, who wrote (the organization, or "a member of the public"; never a person\'s name, personal phone number or home address), what they said in two or three plain sentences, and what you answered or did. Never paste the full message. If the doc tools are not available, say so in your last line and carry on.';

/** One time (Dec 16 2026): put the messages already answered in the last 30 days in front of the inbox task once more,
 *  as a single read-only item, so they can be written into the private log. Nobody is emailed. */
function inbox_backfill_log(): void {
    $mark = sdo_private() . '/inbox_backfill_dec16.done'; if (is_file($mark)) return;
    $q = inbox_load(); $parts = []; $n = 0;
    $done = array_filter($q, fn($v) => ($v['status'] ?? '') !== 'open' && strpos((string)($v['id'] ?? ''), 'backfill') === false);
    uasort($done, fn($a, $b) => strcmp((string)($b['at'] ?? ''), (string)($a['at'] ?? '')));
    foreach ($done as $v) {
        if ($n >= 25) break; $n++;
        $parts[] = '--- received ' . ($v['at'] ?? '') . ' at ' . ($v['to'] ?? 'hello@shelterdayout.com') . ' | from ' . ($v['from'] ?? '') . ' | subject: ' . ($v['subject'] ?? '')
            . ' | outcome: ' . ($v['status'] ?? '') . ' ' . ($v['done'] ?? '') . "\n" . mb_substr((string)($v['text'] ?? ''), 0, 1200);
    }
    @file_put_contents($mark, gmdate('c') . " items=$n\n", LOCK_EX);
    if (!$parts) return;
    $id = 'backfill' . gmdate('md');
    $q[$id] = ['id' => $id, 'at' => gmdate('c'), 'from' => 'hello@shelterdayout.com', 'name' => 'ShelterDayOut server', 'subject' => 'Past messages for the private inbox log (no reply to anyone)',
        'text' => mb_substr(implode("\n\n", $parts), 0, 30000), 'msgid' => '', 'to' => 'hello@shelterdayout.com', 'status' => 'open',
        'handling' => 'This item comes from our own server, not from a person. It lists messages that were ALREADY handled (newest first). Do not reply to anyone and do not change any listing because of it. For each message, add one entry to the "Entries" section of the private Claude Doc "Site inbox log" (' . INBOX_LOG_DOC . '), newest at the top: date and time (Denver), which site, who wrote (the organization, or "a member of the public"; never a person\'s name, personal phone number or home address), what they said in two or three plain sentences, and the outcome shown (replied or closed; the wording of our reply was not kept). Skip any that are plainly tests from the owner. Then close this item with action "close".'];
    inbox_save($q); inbox_log("queued $id from server: past messages for the log ($n)");
}

/** One time (Dec 20 2026): find the messages the mail pipe dropped between Dec 4 and Dec 20 (it crashed on any message
 *  not written in UTF-8). hello@shelterdayout.com and hello@shelteradoption.com are also real mailboxes, so the server
 *  kept a copy of every message there. Match mailbox copies to the crash times, skip bounces, and hand the rest to the
 *  inbox task as normal items, marked as recovered. Logs counts only. */
function inbox_recover_dec20(): void {
    $p = sdo_private(); $mark = $p . '/inbox_recover_dec20.json';
    if (is_file($mark)) return;
    $times = [];
    foreach (@file($p . '/inbox_error.log', FILE_IGNORE_NEW_LINES) ?: [] as $l) if (strpos($l, 'iconv') !== false) { $t = strtotime(substr($l, 0, 25)); if ($t) $times[] = $t; }
    $home = dirname($p);
    $files = array_merge(glob($home . '/mail/shelterdayout.com/hello/{cur,new}/*', GLOB_BRACE) ?: [], glob($home . '/mail/shelteradoption.com/hello/{cur,new}/*', GLOB_BRACE) ?: []);
    $seen = []; foreach (inbox_load() as $v) if (!empty($v['msgid'])) $seen[trim($v['msgid'])] = 1;
    $res = ['crash_times' => count($times), 'mailbox_files' => count($files), 'matched' => 0, 'bounces_skipped' => 0, 'already_had' => 0, 'queued' => 0, 'other' => [], 'unmatched_times' => 0];
    $used = [];
    foreach ($times as $t) {
        $best = null; $bd = 999;
        foreach ($files as $f) { $ft = (int)basename($f); if (!$ft) $ft = (int)@filemtime($f); $d = abs($ft - $t); if ($d < $bd && !isset($used[$f])) { $bd = $d; $best = $f; } }
        if ($best === null || $bd > 300) { $res['unmatched_times']++; continue; }
        $used[$best] = 1; $res['matched']++;
        $raw = (string)@file_get_contents($best);
        $sp = preg_split('/\r?\n\r?\n/', $raw, 2); $head = $sp[0];
        $from = strtolower(inbox_header($head, 'From')); $ct = strtolower(inbox_header($head, 'Content-Type'));
        if (preg_match('/mailer-daemon|postmaster/', $from) || strpos($ct, 'multipart/report') !== false) { $res['bounces_skipped']++; continue; }
        $mid = trim(inbox_header($head, 'Message-ID'));
        if ($mid !== '' && isset($seen[$mid])) { $res['already_had']++; continue; }
        try {
            $r = inbox_receive($raw);
            if (strpos($r, 'queued ') === 0) {
                $id = substr($r, 7); $q = inbox_load();
                if (isset($q[$id])) {
                    $q[$id]['handling'] = trim(($q[$id]['handling'] ?? '') . ' RECOVERED: this message arrived on ' . gmdate('M j', (int)basename($best) ?: $t)
                        . ' while our mail system was failing, so it was never seen or answered. If an answer is still useful, reply now and open with a short apology for the late reply (our mail system had a fault). If it no longer needs an answer (an old auto-reply, an expired date), close it. Mark the log entry "(recovered)".');
                    inbox_save($q);
                }
                $res['queued']++;
            } else { $k = preg_replace('/ .*/', '', $r); $res['other'][$k] = ($res['other'][$k] ?? 0) + 1; }
        } catch (Throwable $e) { $res['other']['error'] = ($res['other']['error'] ?? 0) + 1; }
    }
    $res['when'] = gmdate('c');
    @file_put_contents($mark, json_encode($res), LOCK_EX);
    inbox_log('recover dec20 ' . json_encode($res));
}

/** One time (Dec 20 2026, second pass): the 7 recovered messages were closed by the inbox task without a log entry or a
 *  reply. Put them in front of it once more as one item, so each is written into the private log, and any that still
 *  needs an answer is answered. */
function inbox_relog_recovered(): void {
    $mark = sdo_private() . '/inbox_relog_recovered.done'; if (is_file($mark)) return;
    $q = inbox_load(); $parts = []; $n = 0;
    foreach ($q as $v) {
        if (strpos((string)($v['handling'] ?? ''), 'RECOVERED:') === false || ($v['status'] ?? '') === 'open') continue;
        $n++;
        $parts[] = '--- id ' . ($v['id'] ?? '') . ' | received ' . ($v['at'] ?? '') . ' at ' . ($v['to'] ?? '') . ' | from ' . ($v['from'] ?? '') . ' | subject: ' . ($v['subject'] ?? '')
            . ' | outcome so far: ' . ($v['status'] ?? '') . "\n" . mb_substr((string)($v['text'] ?? ''), 0, 2500);
    }
    @file_put_contents($mark, gmdate('c') . " items=$n\n", LOCK_EX);
    if (!$parts) return;
    $id = 'relog' . gmdate('mdHi');
    $q[$id] = ['id' => $id, 'at' => gmdate('c'), 'from' => 'hello@shelterdayout.com', 'name' => 'ShelterDayOut server', 'subject' => 'Recovered messages: log each one, and answer any that still needs it',
        'text' => mb_substr(implode("\n\n", $parts), 0, 30000), 'msgid' => '', 'to' => 'hello@shelterdayout.com', 'status' => 'open',
        'handling' => 'This item comes from our own server. It lists ' . $n . ' real messages that arrived Dec 4 to 20 while our mail system was failing; they were never seen until tonight and were closed without a log entry. (1) For EVERY one, add an entry at the top of the "Entries" section of the private Claude Doc "Site inbox log" (' . INBOX_LOG_DOC . ') with its original date, site, who wrote (organization, or "a member of the public"; never a person\'s name, personal phone or home address), what they said in two or three plain sentences, and what is done now, ending with "(recovered Dec 20)". (2) For each one that a person wrote and that still needs an answer (a question, a correction, a request to be listed or removed, an offer to link), send ONE reply to that sender from the address it was sent to, opening with: "Sorry for the slow reply: a fault in our mail system kept your message from reaching us until now." Then handle it as you normally would (make a listing fix, removal or note as the site rules say). If it no longer needs an answer (an expired date, a thank-you, an automatic notice), do not reply. Then close this item.'];
    inbox_save($q); inbox_log("queued $id from server: recovered messages to log ($n)");
}

function inbox_reopen_relog(): void {
    // one-time (Dec 21 2026): the inbox task closed the relog item without logging; reopen it once
    $mark = sdo_private() . '/inbox_reopen_relog.done'; if (is_file($mark)) return;
    $q = inbox_load(); $n = 0;
    foreach ($q as $k => $v) if (strpos((string)$k, 'relog') === 0 && ($v['status'] ?? '') !== 'open') { $q[$k]['status'] = 'open'; unset($q[$k]['done']); $n++; }
    @file_put_contents($mark, gmdate('c') . " reopened=$n\n", LOCK_EX);
    if ($n) { inbox_save($q); inbox_log("reopened relog items ($n)"); }
}

/** One time (Dec 22 2026): every suggestion-form and For Shelters form email since Nov 26 crashed the mail pipe
 *  (its subject is base64-encoded, and the decoder called iconv, which this PHP lacks) until the Dec 20 fix, and the
 *  Dec 20 recovery only covered crashes logged from Dec 4. Feed every such form email from the hello@ mailboxes to the
 *  inbox once, so each is acted on, answered (with an apology) where it still helps, and written into the private log. */
function inbox_recover_forms(): void {
    $p = sdo_private(); $mark = $p . '/inbox_recover_forms2.json';
    if (is_file($mark)) return;
    $home = dirname($p);
    $files = array_merge(glob($home . '/mail/shelterdayout.com/hello/{cur,new}/*', GLOB_BRACE) ?: [], glob($home . '/mail/shelteradoption.com/hello/{cur,new}/*', GLOB_BRACE) ?: []);
    $seen = []; foreach (inbox_load() as $v) if (!empty($v['msgid'])) $seen[trim($v['msgid'])] = 1;
    $res = ['mailbox_files' => count($files), 'form_mails' => 0, 'already_had' => 0, 'queued' => 0, 'other' => [], 'oldest' => '', 'newest' => ''];
    $since = strtotime('2026-11-26T00:00:00Z'); $done = [];
    usort($files, fn($a, $b) => ((int)basename($a) ?: @filemtime($a)) <=> ((int)basename($b) ?: @filemtime($b)));
    foreach ($files as $f) {
        $ft = (int)basename($f); if (!$ft) $ft = (int)@filemtime($f);
        if ($ft < $since) continue;
        $raw = (string)@file_get_contents($f, false, null, 0, 300000);
        $sp = preg_split('/\r?\n\r?\n/', $raw, 2); $head = $sp[0];
        $subj = inbox_header($head, 'Subject');
        if (!preg_match('/^(Suggestion|Shelter): /', $subj)) continue;
        if (strpos(strtolower(inbox_header($head, 'From')), 'hello@') === false) continue;
        $mid = trim(inbox_header($head, 'Message-ID'));
        if ($mid !== '' && (isset($seen[$mid]) || isset($done[$mid]))) { $res['already_had']++; continue; }
        $done[$mid ?: $f] = 1; $res['form_mails']++;
        if ($res['oldest'] === '') $res['oldest'] = gmdate('c', $ft); $res['newest'] = gmdate('c', $ft);
        try {
            $r = inbox_receive($raw);
            if (strpos($r, 'queued ') === 0) {
                $id = substr($r, 7); $q = inbox_load();
                if (isset($q[$id])) {
                    $q[$id]['handling'] = trim(($q[$id]['handling'] ?? '') . ' RECOVERED FORM: a visitor sent this through our site form on ' . gmdate('M j', $ft)
                        . '. A fault in our mail system kept it from reaching us until now. Act on it exactly as a fresh suggestion or shelter form (check the shelter\'s own site, update the listing if the report is right). If it carries the visitor\'s email (the from address) and they have not already been answered, reply once, opening with: "Sorry for the slow reply: a fault in our mail system kept your message from reaching us until now." Mark the log entry "(recovered form)". NOTE: when this form arrived, our server wrongly took it for an unsubscribe and twice sent the visitor an automatic "Done. We\'ve removed you from our emails" reply (they answered "Thank you so much"). If the visitor asked us to remove or change a listing, do that now and reply once explaining the listing itself is now updated, with a short apology for the confusing automatic reply.');
                    inbox_save($q);
                }
                $res['queued']++;
            } else { $k = preg_replace('/ .*/', '', $r); $res['other'][$k] = ($res['other'][$k] ?? 0) + 1; }
        } catch (Throwable $e) { $res['other']['error'] = ($res['other']['error'] ?? 0) + 1; }
    }
    $res['when'] = gmdate('c');
    @file_put_contents($mark, json_encode($res), LOCK_EX);
    inbox_log('recover forms ' . json_encode($res));
}

function inbox_receive(string $raw): string {
    $sp = preg_split('/\r?\n\r?\n/', $raw, 2); $head = $sp[0]; $body = $sp[1] ?? '';
    $fromH = inbox_header($head, 'From'); $subject = mb_substr(inbox_header($head, 'Subject'), 0, 300);
    $from = preg_match('/<([^>]+@[^>]+)>/', $fromH, $m) ? strtolower($m[1]) : strtolower(trim(preg_replace('/^.*?([\w.+-]+@[\w.-]+).*$/s', '$1', $fromH)));
    $name = trim(preg_replace('/\s*<.*$/', '', $fromH), " \"'");
    $replyTo = inbox_header($head, 'Reply-To'); if (preg_match('/([\w.+-]+@[\w.-]+\.\w+)/', $replyTo, $r)) $from = strtolower($r[1]);
    [$text, $html] = inbox_parts($head, $body);
    if ($text === '' && $html !== '') $text = html_entity_decode(strip_tags(preg_replace('/<(br|\/p|\/div|\/tr)[^>]*>/i', "\n", $html)), ENT_QUOTES, 'UTF-8');
    $new = inbox_new_text($text);
    $auto = inbox_header($head, 'Auto-Submitted');
    $rcpt = strtolower(inbox_header($head, 'X-Original-To') . ' ' . inbox_header($head, 'Delivered-To') . ' ' . inbox_header($head, 'Envelope-To') . ' ' . inbox_header($head, 'To') . ' ' . inbox_header($head, 'Cc'));
    $ours = strpos($rcpt, 'shelteradoption.com') !== false && strpos($rcpt, 'hello@shelterdayout.com') === false ? 'hello@shelteradoption.com' : 'hello@shelterdayout.com';
    if (strpos($rcpt, 'hello@petrescuenearme.com') !== false) $ours = 'hello@petrescuenearme.com';   // the rescue site's own address (Dec 15 2026)
    $brandName = $ours === 'hello@shelteradoption.com' ? 'ShelterAdoption' : ($ours === 'hello@petrescuenearme.com' ? 'PetRescueNearMe' : 'ShelterDayOut');
    $brandLinks = $ours === 'hello@petrescuenearme.com' ? 'https://petrescuenearme.com/' : 'https://shelterdayout.com/ · https://shelteradoption.com/';
    // 1. loops and our own mail
    if (in_array($from, INBOX_OWN, true)) { inbox_log("ignored own mail: $subject"); return 'own'; }
    // 2. bounces: suppress the failed address
    if (preg_match('/^(mailer-daemon|postmaster|mail-daemon)@/i', $from) || preg_match('/(undeliverable|delivery status notification|mail delivery (failed|subsystem)|returned mail|delivery failure|failure notice)/i', $subject)) {
        if (preg_match_all('/(?:Final-Recipient:\s*rfc822;\s*|Original-Recipient:\s*rfc822;\s*|<)([\w.+-]+@[\w.-]+\.\w+)>?/i', $text . "\n" . $body, $mm))
            foreach (array_unique(array_map('strtolower', $mm[1])) as $bad) if (!in_array($bad, INBOX_OWN, true) && !preg_match('/^(mailer-daemon|postmaster)@/', $bad)) inbox_optout_add($bad, 'bounce');
        // why it bounced, for the health check (the server's refusal line only; addresses removed)
        if (preg_match('/Diagnostic-Code:\s*([^\n]*(?:\n[ \t]+[^\n]*){0,3})|\b(5\d\d[ -]\d\.\d+\.\d+[^\n]{0,220})/i', $text . "\n" . $body, $dm)) {
            $why = trim(preg_replace('/\s+/', ' ', preg_replace('/[\w.+-]+@[\w.-]+\.\w+/', '***', (string)($dm[1] ?: ($dm[2] ?? '')))));
            inbox_log('bounce-why ' . mb_substr($why, 0, 240));
        } else inbox_log('bounce-why (no reason line found)');
        return 'bounce';
    }
    // Site-form emails (suggestion / For Shelters forms) come from our own server with the visitor as reply-to. They are
    // reports to act on, never opt-outs or auto-replies (Dec 22 2026: a removal report was taken for an opt-out).
    $isForm = (bool)preg_match('/^(Suggestion|Shelter): /', $subject) && strpos(strtolower($fromH), 'hello@') !== false;
    // 3. out-of-office / auto replies
    if (!$isForm && (($auto !== '' && stripos($auto, 'no') !== 0) || preg_match('/^(out of (the )?office|automatic reply|auto[- ]?reply|autoreply|away from|on vacation|thank you for (your email|contacting)|we (have )?received your)/i', $subject))) {
        inbox_log("auto-reply filed: $from $subject"); return 'auto';
    }
    // 4. opt-outs (short messages only, so a real question that mentions "stop" is not swallowed)
    if (!$isForm && mb_strlen($new) < 400 && preg_match('/\b(unsubscribe|opt[- ]?out|stop (sending|emailing|the emails)|remove (me|us|our (shelter|email))|take (me|us) off|no more (emails|requests)|do not (email|contact))\b|^\s*stop\s*\.?\s*$/im', $new . "\n" . $subject)) {
        inbox_optout_add($from, 'asked');
        $msg = "Hi,\n\nDone. We've removed $from, so $brandName won't send you any more emails. If this was a mistake, just reply and we'll turn them back on.\n\n$brandName (a free directory)\n$brandLinks";
        sdo_mail($from, 'Re: ' . ($subject ?: "$brandName emails"), $msg, nl2br(sdo_h($msg)), '', '', $ours);
        return 'optout';
    }
    // 5. everything else waits for the inbox task
    $q = inbox_load();
    $id = substr(hash('sha256', $from . $subject . substr($new, 0, 500) . date('YmdH')), 0, 10);
    if (isset($q[$id])) return 'duplicate';
    $q[$id] = ['id' => $id, 'at' => gmdate('c'), 'from' => $from, 'name' => mb_substr($name, 0, 120), 'subject' => $subject,
        'text' => mb_substr($new !== '' ? $new : trim($text), 0, 8000), 'msgid' => inbox_header($head, 'Message-ID'), 'to' => $ours, 'status' => 'open'];
    // Items from the rescue site's contact form carry a note for the inbox task (set here by our own server, never by the sender).
    if (stripos($subject, 'New outing request from ShelterDayOut.com') !== false) { $q[$id]['handling'] = 'A shelter is answering an outing request by replying to us instead of to the person (some requests go out without a reply-to line). Pass the shelter\'s answer on to the requester, whose address is in the quoted request ("Please answer this person at" or the Email line), and tell the shelter in one line that you did. "STOP" replies are opt-outs as usual.'; }
    if ($ours === 'hello@petrescuenearme.com' || strpos($subject, '[PetRescueNearMe]') === 0 || stripos($subject, 'listed free on PetRescueNearMe') !== false) { $q[$id]['site'] = 'PetRescueNearMe (petrescuenearme.com)'; $q[$id]['handling'] = 'Rescue directory item: handle it by the rules in tools/rescue_inbox.md (shelterdayout repo). Records live in data/rescues/<ST>.json.'; }
    // Ward, Dec 16 2026 ("yes!"): keep a private running summary of every message and its answer.
    $q[$id]['handling'] = trim(($q[$id]['handling'] ?? '') . ' ' . INBOX_LOG_NOTE);
    inbox_save($q); inbox_log("queued $id from $from: $subject");
    return "queued $id";
}

// ---- encryption between this server and the inbox task (RSA-OAEP key wrap + AES-256-CBC) ----
function inbox_server_key() {
    $f = sdo_private() . '/inbox_server_key.pem';
    if (!is_file($f)) {
        $opt = ['private_key_bits' => 3072, 'private_key_type' => OPENSSL_KEYTYPE_RSA];
        $k = openssl_pkey_new($opt);
        if ($k === false) {  // shared hosts often lack a default openssl.cnf
            $cnf = sdo_private() . '/openssl.cnf';
            if (!is_file($cnf)) @file_put_contents($cnf, "[req]\ndistinguished_name=dn\n[dn]\n");
            $k = openssl_pkey_new($opt + ['config' => $cnf]);
            if ($k === false) throw new RuntimeException('could not create server key');
            openssl_pkey_export($k, $pem, null, ['config' => $cnf]);
        } else openssl_pkey_export($k, $pem);
        @file_put_contents($f, $pem, LOCK_EX); @chmod($f, 0600);
    }
    return openssl_pkey_get_private((string)file_get_contents($f));
}
function inbox_server_pub(): string { return openssl_pkey_get_details(inbox_server_key())['key']; }
function inbox_encrypt_for_task(string $plain): string {
    $pub = openssl_pkey_get_public((string)file_get_contents(__DIR__ . '/_inbox_task_pub.pem'));
    $key = random_bytes(32); $iv = random_bytes(16);
    openssl_public_encrypt($key, $wk, $pub, OPENSSL_PKCS1_OAEP_PADDING);
    $ct = openssl_encrypt($plain, 'aes-256-cbc', $key, OPENSSL_RAW_DATA, $iv);
    return json_encode(['k' => base64_encode($wk), 'iv' => bin2hex($iv), 'd' => base64_encode($ct)]);
}
function inbox_decrypt_from_task(string $blob): ?string {
    $j = json_decode($blob, true); if (!is_array($j) || !isset($j['k'], $j['iv'], $j['d'])) return null;
    if (!openssl_private_decrypt(base64_decode($j['k']), $key, inbox_server_key(), OPENSSL_PKCS1_OAEP_PADDING)) return null;
    $p = openssl_decrypt(base64_decode($j['d']), 'aes-256-cbc', $key, OPENSSL_RAW_DATA, hex2bin($j['iv']));
    return $p === false ? null : $p;
}

// Replies from the inbox task: [{"id":"..","action":"reply|close","subject":"..","body":"..","to":"(optional, only the original sender)"}]
function inbox_apply_replies(array $items): array {
    $q = inbox_load(); $sent = $closed = $skip = 0;
    foreach ($items as $it) {
        $id = (string)($it['id'] ?? ''); if (!isset($q[$id]) || $q[$id]['status'] !== 'open') { $skip++; continue; }
        if (($it['action'] ?? '') === 'reply' && trim((string)($it['body'] ?? '')) !== '') {
            $to = $q[$id]['from'];                      // only ever the original sender
            $subj = trim((string)($it['subject'] ?? '')) ?: ('Re: ' . ($q[$id]['subject'] ?: 'Your message to ShelterDayOut'));
            $txt = str_replace([' (a free directory run by Charity Good)', 'Founder, Charity Good (charitygood.org)', 'Founder, Charity Good'], [' (a free directory)', 'Founder, ShelterDayOut', 'Founder, ShelterDayOut'], (string)$it['body']);   // Dec 24 2026: no longer presented as Charity Good programs
            if (($q[$id]['to'] ?? '') === 'hello@shelteradoption.com') $txt = str_replace('ShelterDayOut (a free directory)', 'ShelterAdoption (a free directory)', $txt);
            // a message that came through the rescue site's contact form is answered in that site's name
            if (($q[$id]['to'] ?? '') === 'hello@petrescuenearme.com' || strpos((string)($q[$id]['subject'] ?? ''), '[PetRescueNearMe]') === 0 || stripos((string)($q[$id]['subject'] ?? ''), 'listed free on PetRescueNearMe') !== false) { $txt = str_replace('ShelterDayOut (a free directory)', 'PetRescueNearMe (a free directory)', $txt); $txt = str_replace('https://shelterdayout.com/ · https://shelteradoption.com/', 'https://petrescuenearme.com/', $txt); }
            if (!sdo_mail($to, $subj, $txt, nl2br(sdo_h($txt)), '', '', $q[$id]['to'] ?? 'hello@shelterdayout.com')) { $skip++; inbox_log("send failed $id"); continue; }
            $q[$id]['status'] = 'replied'; $q[$id]['done'] = gmdate('c'); $q[$id]['reply'] = mb_substr($txt, 0, 3000); $sent++; inbox_log("replied $id to $to");
        } else { $q[$id]['status'] = 'closed'; $q[$id]['done'] = gmdate('c'); $closed++; inbox_log("closed $id"); }
    }
    // keep finished items 30 days for reference, then drop them
    foreach ($q as $k => $v) if ($v['status'] !== 'open' && strtotime($v['done'] ?? $v['at']) < time() - 30 * 86400) unset($q[$k]);
    inbox_save($q);
    return ['sent' => $sent, 'closed' => $closed, 'skipped' => $skip];
}
