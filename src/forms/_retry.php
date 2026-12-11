<?php
// Outing requests that could not be emailed to the shelter are kept here and sent again automatically
// (twice an hour, from api/inbox.php) instead of being lost. Private folder only; logs hold counts, never text.
declare(strict_types=1);
require_once __DIR__ . '/_email.php';

function retry_dir(): string {
    $p = dirname(__DIR__, 3) . '/sdo_private';
    return is_dir($p) ? $p : dirname(__DIR__, 2) . '/sdo_private';
}
function retry_log(string $s): void { @file_put_contents(retry_dir() . '/retry.log', gmdate('c') . " $s\n", FILE_APPEND | LOCK_EX); }

/** Keep a request that failed to send. Returns true when it is safely stored. */
function retry_save(array $item): bool {
    $item += ['tries' => 0, 'first' => gmdate('c')];
    return (bool)@file_put_contents(retry_dir() . '/retry_requests.jsonl', json_encode($item, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX);
}

/** Try one stored request: all addresses together first, then one by one. */
function retry_send(array $x): bool {
    $to = array_values(array_filter((array)($x['to'] ?? []), fn($e) => filter_var($e, FILTER_VALIDATE_EMAIL)));
    if (!$to) return false;
    if (sdo_mail(implode(', ', $to), (string)$x['subject'], (string)$x['body'], (string)$x['html'], (string)($x['reply'] ?? ''), 'hello@shelterdayout.com')) return true;
    retry_log('fail ' . ($x['listing'] ?? '') . ' reason=' . substr((string)(error_get_last()['message'] ?? 'none given'), 0, 160));
    // Last resort: same email with the bare reply address (no name), so one odd header can't hold a request back.
    if (filter_var((string)($x['email'] ?? ''), FILTER_VALIDATE_EMAIL) && sdo_mail(implode(', ', $to), (string)$x['subject'], (string)$x['body'], (string)$x['html'], (string)$x['email'], 'hello@shelterdayout.com')) return true;
    // Still refused. Work out which part the mail server objects to, trying simpler versions of the same request (Dec 10, 2026).
    $low = array_map('strtolower', $to); $dom = substr((string)strrchr($low[0], '@'), 1); $mx = [];
    $hasMx = @getmxrr($dom, $mx) ? count($mx) : 0; $hasA = @checkdnsrr($dom, 'A') ? 1 : 0;
    $rep = filter_var((string)($x['email'] ?? ''), FILTER_VALIDATE_EMAIL) ? (string)$x['email'] : '';
    $plain = function (string $toAddr, string $subject, string $text) use ($rep): bool {
        $h = ['From: ShelterDayOut <hello@shelterdayout.com>', 'MIME-Version: 1.0', 'Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: base64'];
        if ($rep !== '') $h[] = 'Reply-To: ' . $rep;
        return @mail($toAddr, '=?UTF-8?B?' . base64_encode(str_replace(["\r", "\n"], ' ', $subject)) . '?=', chunk_split(base64_encode($text)), implode("\r\n", $h), '-fhello@shelterdayout.com');
    };
    $s1 = $plain(implode(', ', $low), (string)$x['subject'], (string)$x['body']);
    $s2 = false;
    if (!$s1) { $s2 = $plain(implode(', ', $low), 'New outing request from ShelterDayOut.com',
        "Hello,\n\nSomeone found your day-out program on ShelterDayOut.com (https://shelterdayout.com) and asked to take one of your animals on an outing.\n\n"
        . "Name: " . (string)($x['name'] ?? '') . "\nEmail: " . $rep . "\nPhone: " . (string)($x['phone'] ?? '') . "\nPreferred date(s): " . (string)($x['when'] ?? '') . "\n\n"
        . "Reply to this email to reach them directly. You decide whether to approve the outing under your own rules.\nTo stop receiving requests, reply STOP.\n\n"
        . "ShelterDayOut.com, a free program of Charity Good, 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903\n"); }
    retry_log('diag ' . ($x['listing'] ?? '') . " mx=$hasMx a=$hasA plain_text=" . ($s1 ? 'sent' : 'refused') . ' short_note=' . ($s1 ? 'n/a' : ($s2 ? 'sent' : 'refused'))
        . ' text_len=' . strlen((string)$x['body']) . ' html_len=' . strlen((string)$x['html']) . ' links_in_text=' . preg_match_all('~https?://~', (string)$x['body']));
    if ($s1 || $s2) return true;
    // mail() gives no reason, so hand the short note to the server's mail program directly and record what it says.
    if (function_exists('proc_open') && $rep !== '') {
        $msg = "From: ShelterDayOut <hello@shelterdayout.com>\nTo: " . implode(', ', $low) . "\nReply-To: $rep\nSubject: New outing request from ShelterDayOut.com\nMIME-Version: 1.0\nContent-Type: text/plain; charset=UTF-8\n\n"
             . "Hello,\n\nSomeone found your day-out program on ShelterDayOut.com and asked to take one of your animals on an outing.\n\nName: " . (string)($x['name'] ?? '') . "\nEmail: $rep\nPhone: " . (string)($x['phone'] ?? '') . "\nPreferred date(s): " . (string)($x['when'] ?? '')
             . "\n\nReply to this email to reach them directly. You decide whether to approve the outing under your own rules.\nTo stop receiving requests, reply STOP.\n\nShelterDayOut.com, a free program of Charity Good, 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903\n";
        $bin = (string)(ini_get('sendmail_path') ?: '/usr/sbin/sendmail -t -i'); $bin = strtok($bin, ' ') ?: '/usr/sbin/sendmail';
        $p = @proc_open([$bin, '-t', '-i', '-fhello@shelterdayout.com'], [0 => ['pipe', 'r'], 1 => ['pipe', 'w'], 2 => ['pipe', 'w']], $pipes);
        if (is_resource($p)) {
            fwrite($pipes[0], $msg); fclose($pipes[0]);
            $out = trim((string)stream_get_contents($pipes[1]) . ' ' . (string)stream_get_contents($pipes[2])); fclose($pipes[1]); fclose($pipes[2]);
            $code = proc_close($p);
            $out = preg_replace('/[A-Za-z0-9._%+-]+@/', '***@', preg_replace('/\s+/', ' ', $out));   // no personal addresses in the log
            retry_log('server ' . ($x['listing'] ?? '') . " exit=$code says=" . substr($out, 0, 400));
            if ($code === 0) return true;
        } else { retry_log('server ' . ($x['listing'] ?? '') . ' could not start the mail program'); }
    } else { retry_log('server ' . ($x['listing'] ?? '') . ' direct check not available on this host'); }
    // Which address does the server object to: the shelter's, or the requester's (it appears in every version above)?
    $run = function (array $args, string $in = '') { $p = @proc_open($args, [0 => ['pipe', 'r'], 1 => ['pipe', 'w'], 2 => ['pipe', 'w']], $pp); if (!is_resource($p)) return [-1, ''];
        fwrite($pp[0], $in); fclose($pp[0]); $o = trim((string)stream_get_contents($pp[1]) . ' ' . (string)stream_get_contents($pp[2])); fclose($pp[1]); fclose($pp[2]); $c = proc_close($p);
        return [$c, substr(preg_replace('/[A-Za-z0-9._%+-]+@/', '***@', preg_replace('/\s+/', ' ', $o)), 0, 300)]; };
    if (function_exists('proc_open')) {
        $bin = strtok((string)(ini_get('sendmail_path') ?: '/usr/sbin/sendmail'), ' ') ?: '/usr/sbin/sendmail';
        [$c1, $o1] = $run([$bin, '-bv', $low[0]]); [$c2, $o2] = $rep !== '' ? $run([$bin, '-bv', $rep]) : [-2, ''];
        retry_log('check ' . ($x['listing'] ?? '') . ' path=' . (string)ini_get('sendmail_path') . " shelter_addr: exit=$c1 $o1 | requester_addr: exit=$c2 $o2");
        $foot = "\n\nYou decide whether to approve the outing under your own rules. To stop receiving requests, reply STOP.\n\nShelterDayOut.com, a free program of Charity Good, 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903\n";
        $head = "From: ShelterDayOut <hello@shelterdayout.com>\nTo: " . implode(', ', $low) . "\nSubject: New outing request from ShelterDayOut.com\nMIME-Version: 1.0\nContent-Type: text/plain; charset=UTF-8\n";
        $who = "Name: " . (string)($x['name'] ?? '') . "\nPhone: " . (string)($x['phone'] ?? '') . "\nPreferred date(s): " . (string)($x['when'] ?? '');
        // A: requester's email only in the text, not in the reply line
        [$ca, $oa] = $run([$bin, '-t', '-i', '-fhello@shelterdayout.com'], $head . "\nHello,\n\nSomeone found your day-out program on ShelterDayOut.com and asked to take one of your animals on an outing.\n\n$who\nEmail: $rep$foot");
        retry_log('test_a ' . ($x['listing'] ?? '') . " (email in text only) exit=$ca $oa"); if ($ca === 0) return true;
        // B: requester's email nowhere; the shelter replies to us and the inbox passes it on
        [$cb, $ob] = $run([$bin, '-t', '-i', '-fhello@shelterdayout.com'], $head . "Reply-To: hello@shelterdayout.com\n\nHello,\n\nSomeone found your day-out program on ShelterDayOut.com and asked to take one of your animals on an outing.\n\n$who\n\nReply to this email and we will put you in touch with them straight away.$foot");
        retry_log('test_b ' . ($x['listing'] ?? '') . " (no requester email) exit=$cb $ob"); if ($cb === 0) return true;
    }
    $any = false;
    if (count($to) > 1) foreach ($to as $one) { if (sdo_mail($one, (string)$x['subject'], (string)$x['body'], (string)$x['html'], (string)($x['reply'] ?? ''), 'hello@shelterdayout.com')) $any = true; }
    return $any;
}

/** One-time: rebuild the requests that failed before this safety net existed (Nov 29 - Dec 3, 2026) from the private log. */
function retry_backfill(): void {
    $dir = retry_dir(); $mark = $dir . '/retry_backfill_done';
    if (is_file($mark)) return;
    @file_put_contents($mark, gmdate('c'));
    $listings = json_decode((string)@file_get_contents(__DIR__ . '/listings.json'), true) ?: [];
    $rows = []; $f = @fopen($dir . '/submissions.csv', 'r'); if (!$f) return;
    while (($r = fgetcsv($f, null, ",", "\"", "\\")) !== false) { if (count($r) >= 9 && $r[1] === 'request') $rows[] = $r; }
    fclose($f);
    $sent = []; foreach ($rows as $r) if ($r[8] === 'sent') $sent[$r[2] . '|' . strtolower(trim($r[5]))] = 1;
    $done = []; $n = 0;
    foreach ($rows as $r) {
        if ($r[8] !== 'FAILED') continue;
        $key = $r[2] . '|' . strtolower(trim($r[5]));
        if (isset($sent[$key]) || isset($done[$key])) continue;   // already reached this shelter, or already rebuilt once
        $done[$key] = 1;
        $L = $listings[$r[2]] ?? null; if (!$L || !filter_var($r[5], FILTER_VALIDATE_EMAIL)) continue;
        $to = array_values(array_filter(array_unique(array_merge(!empty($L['email_program']) ? [$L['email_program']] : [], !empty($L['email_main']) ? [$L['email_main']] : [])), fn($e) => filter_var($e, FILTER_VALIDATE_EMAIL)));
        if (!$to) continue;
        $name = $r[4]; $email = $r[5]; $page = 'https://shelterdayout.com/listings/' . $r[2] . '/';
        $summary = "Name: $name\nEmail: $email" . ($r[6] !== '' ? "\nPhone: " . $r[6] : '') . ($r[7] !== '' ? "\nPreferred date(s): " . $r[7] : '');
        $body = "NEW OUTING REQUEST FROM SHELTERDAYOUT.COM\n==========================================\n\nHello " . $L['org'] . ",\n\n"
            . $name . " found your program on ShelterDayOut.com (https://shelterdayout.com) and sent this request through your listing on " . substr($r[0], 0, 10) . ". A sending problem on our side delayed it, and we're sorry for the wait.\n" . $page . "\n\n"
            . "Reply to this email to reach " . $name . " directly. ShelterDayOut doesn't arrange outings; you decide whether to approve this request under your own rules and agreements.\n\n"
            . "----- Request sent via ShelterDayOut.com -----\n" . $summary . "\n----------------------------------------------\n\n"
            . "Your listing: " . $page . "\nTo stop receiving requests, reply STOP.\n\n"
            . "ShelterDayOut.com - https://shelterdayout.com\nA free program of Charity Good (charitygood.org).\nCharity Good, 121 South Tejon Street, Suite 900, Colorado Springs, CO 80903\n";
        $html = sdo_html_email([
            'kicker' => 'New outing request from ShelterDayOut.com',
            'title' => $name . ' wants to take one of your animals out!',
            'intro' => $name . ' found ' . $L['org'] . "'s program on ShelterDayOut.com and sent this request on " . substr($r[0], 0, 10) . ". A sending problem on our side delayed it, and we're sorry for the wait. Just hit Reply to answer them directly. You decide whether to approve the outing under your own rules.",
            'rows' => ['Name' => $name, 'Email' => $email, 'Phone' => $r[6], 'Preferred date(s)' => $r[7], 'First sent' => $r[0]],
            'message' => '',
            'buttons' => [['Reply to ' . $name, 'mailto:' . $email . '?subject=' . rawurlencode('Your outing request for ' . $L['org']), true], ['View your ShelterDayOut listing', $page]],
            'note' => 'To stop receiving requests, reply STOP.',
            'footer_links' => [['ShelterDayOut.com', 'https://shelterdayout.com'], ['Your listing', $page]],
        ]);
        if (retry_save(['listing' => $r[2], 'to' => $to, 'subject' => 'New outing request from ShelterDayOut.com: ' . $name, 'body' => $body, 'html' => $html,
                        'reply' => $name . ' <' . $email . '>', 'name' => $name, 'email' => $email, 'phone' => $r[6], 'when' => $r[7], 'backfill' => 1])) $n++;
    }
    retry_log("backfill queued $n");
}

/** Send what is waiting. A request is tried twice an hour for 3 days, then handed to the inbox as a note. */
function retry_tick(): array {
    $dir = retry_dir(); $file = $dir . '/retry_requests.jsonl';
    $lock = @fopen($dir . '/retry.lock', 'c'); if (!$lock || !flock($lock, LOCK_EX | LOCK_NB)) return ['busy' => true];
    retry_backfill();
    $lines = @file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [];
    if (!$lines) { flock($lock, LOCK_UN); return ['waiting' => 0]; }
    @file_put_contents($file, '', LOCK_EX);   // anything saved while we work is appended after this and kept
    $keep = []; $ok = 0; $gave = 0;
    foreach ($lines as $ln) {
        $x = json_decode($ln, true); if (!is_array($x)) continue;
        if ($ok < 10 && retry_send($x)) {
            $ok++;
            $f = @fopen($dir . '/submissions.csv', 'a');
            if ($f) { fputcsv($f, [gmdate('Y-m-d H:i:s') . ' UTC', 'request', (string)($x['listing'] ?? ''), implode(' ', (array)$x['to']), (string)($x['name'] ?? ''), (string)($x['email'] ?? ''), (string)($x['phone'] ?? ''), (string)($x['when'] ?? ''), 'sent', 'retry']); fclose($f); }
            continue;
        }
        $x['tries'] = (int)($x['tries'] ?? 0) + 1;
        if ($x['tries'] >= 144) {
            $gave++;
            @mail('hello@shelterdayout.com', 'Outing request could not be delivered', "An outing request for listing " . ($x['listing'] ?? '') . " could not be emailed to the shelter after 3 days of trying. Shelter address(es): " . implode(', ', (array)$x['to']) . "\nRequester: " . ($x['name'] ?? '') . ' <' . ($x['email'] ?? '') . ">\nPlease check the shelter's address and pass the request on.\n", "From: ShelterDayOut <hello@shelterdayout.com>", '-fhello@shelterdayout.com');
            continue;
        }
        $keep[] = json_encode($x, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    }
    if ($keep) @file_put_contents($file, implode("\n", $keep) . "\n", FILE_APPEND | LOCK_EX);
    retry_log("sent $ok waiting " . count($keep) . " gave_up $gave");
    flock($lock, LOCK_UN);
    return ['sent' => $ok, 'waiting' => count($keep), 'gave_up' => $gave];
}
