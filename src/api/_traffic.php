<?php
// Shared traffic summary (aggregates only), used by traffic.php and traffic_push.php.
function sdo_traffic_summary(): array {
    @set_time_limit(120);
    $SE = '/(^|\.)(google|bing|duckduckgo|yahoo|ecosia|brave|startpage|yandex|baidu|kagi|perplexity|chatgpt|openai)\./';
    $out = ['generated' => gmdate('c'), 'timezone' => 'America/Denver', 'sites' => []];
    foreach (['dayout' => 'shelterdayout.com', 'adopt' => 'shelteradoption.com', 'rescue' => 'petrescuenearme.com', 'furark' => 'furark.com'] as $key => $host) {
        $days = []; $pages = []; $refs = [];
        $d7 = (new DateTime('now', new DateTimeZone('America/Denver')))->modify('-6 days')->format('Y-m-d');
        foreach (['hits', 'hits_people'] as $sub) {
            foreach (glob(sdo_private() . "/$sub/$key/*.log") ?: [] as $f) {
                $d = basename($f, '.log'); if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $d)) continue;
                if ($sub === 'hits_people') { [$rows, $bad] = sdo_people_lines($key, $f); if ($bad) $days[$d]['scr'] = $bad; }
                else { $rows = []; foreach (file($f, FILE_IGNORE_NEW_LINES) ?: [] as $line) { $x = explode("\t", $line); if (count($x) >= 5) $rows[] = $x; } }
                foreach ($rows as $x) {
                    $p = $sub === 'hits' ? '' : 'p';
                    $days[$d][$p . 'v'] = ($days[$d][$p . 'v'] ?? 0) + 1; $days[$d][$p . 'u'][$x[1]] = 1;
                    if ($x[3] !== '' && preg_match($SE, $x[3])) $days[$d][$p . 's'] = ($days[$d][$p . 's'] ?? 0) + 1;
                    if ($sub === 'hits' && $d >= $d7) { $pages[$x[2]] = ($pages[$x[2]] ?? 0) + 1; if ($x[3] !== '') $refs[$x[3]] = ($refs[$x[3]] ?? 0) + 1; }
                }
            }
        }
        ksort($days); $daily = []; $tv = $tu = $tpv = $tpu = 0;
        foreach ($days as $d => $x) {
            $u = count($x['u'] ?? []); $pu = count($x['pu'] ?? []);
            $tv += $x['v'] ?? 0; $tu += $u; $tpv += $x['pv'] ?? 0; $tpu += $pu;
            $daily[] = ['date' => $d, 'views' => $x['v'] ?? 0, 'visitors' => $u, 'search_visits' => $x['s'] ?? 0,
                'people_views' => $x['pv'] ?? 0, 'people_visitors' => $pu, 'people_search_visits' => $x['ps'] ?? 0, 'scraper_visits_removed' => $x['scr'] ?? 0,
                'total_views' => $tv, 'total_visitors' => $tu, 'total_people_views' => $tpv, 'total_people_visitors' => $tpu];
        }
        arsort($pages); arsort($refs);
        $out['sites'][$host] = ['daily' => $daily, 'top_pages_7d' => array_slice($pages, 0, 25, true), 'top_referrers_7d' => array_slice($refs, 0, 25, true)];
    }
    $out['impact'] = sdo_impact_summary();
    try { $out['ai_crawlers'] = sdo_ai_crawlers(); } catch (Throwable $e) { $out['ai_crawlers'] = ['error' => substr($e->getMessage(), 0, 200)]; }
    $of = dirname(__DIR__) . '/forms/_outreach.php';
    if (is_file($of)) { try { require_once $of; $out['outreach'] = outreach_summary(); } catch (Throwable $e) {} }
    foreach (['dayout' => 'shelterdayout.com', 'adopt' => 'shelteradoption.com', 'rescue' => 'petrescuenearme.com', 'furark' => 'furark.com'] as $k => $h) { $out['sites'][$h]['people_sources'] = sdo_sources($k); $out['sites'][$h]['scraper_probe'] = sdo_scraper_probe($h); $out['sites'][$h]['diag'] = sdo_diag($k); }
    return $out;
}

// Who is the scraper? (added Dec 7 2026, Ward: "can we block this?") Our own counter keeps no addresses, so this reads the web
// host's standard access log (kept for security, as the privacy page says) and reports ONLY totals: for page requests that look
// like the scraper (desktop Chrome on Linux, no referring page), how many requests and how many different addresses came from
// each network, named by the network's owner (its reverse-DNS domain). No full address is ever returned or stored; a network
// prefix (first three numbers) is returned only for heavy automated sources so they can be blocked. Cached 1 hour.
function sdo_scraper_probe(string $host): array {
    $cache = sdo_private() . "/scraper_probe_$host.json";
    $c = json_decode((string)@file_get_contents($cache), true);
    if (is_array($c) && ($c['t'] ?? 0) > time() - 1500 && !empty($c['v4'])) return $c['d'];
    $d = ['log_found' => false];
    try {
        // Hosts keep the per-site access log in different places and under different names; look in the usual ones.
        $key = explode('.', $host)[0]; $cands = []; $seen = 0; $dirs = [];
        $env = getenv('HOME'); if ($env) $dirs[] = $env;
        for ($i = 0, $dir = dirname(sdo_private()); $i < 6 && $dir !== '/' && $dir !== '.'; $i++, $dir = dirname($dir)) $dirs[] = $dir;
        foreach (array_unique($dirs) as $dir) {
            foreach (['access-logs', 'logs', 'access_logs', 'log'] as $sub) {
                if (!@is_dir("$dir/$sub")) continue;
                $seen++;
                foreach (@scandir("$dir/$sub") ?: [] as $f) {
                    if (stripos($f, $key) === false || preg_match('/\.(gz|bz2|zip)$|ftp|error|bytes/i', $f) || !@is_readable("$dir/$sub/$f") || !@is_file("$dir/$sub/$f")) continue;
                    $cands["$dir/$sub/$f"] = (stripos($f, 'ssl') !== false ? 2 : 1) * 1e12 + (int)@filemtime("$dir/$sub/$f");
                }
            }
        }
        arsort($cands); $cands = array_keys($cands);
        $d['log_folders_seen'] = $seen; $d['log_files_matching'] = count($cands);
        if ($cands) {
            $d['log_found'] = true;
            $f = $cands[0]; $size = filesize($f); $fh = fopen($f, 'r');
            if ($size > 12000000) { fseek($fh, $size - 12000000); fgets($fh); }   // the newest 12 MB is plenty for a day
            $cut = time() - 86400; $per = []; $total = 0; $pages = 0; $uas = [];
            while (($line = fgets($fh)) !== false) {
                if (!preg_match('/^(\S+) \S+ \S+ \[([^\]]+)\] "GET (\S+) [^"]*" (\d{3}) \S+ "([^"]*)" "([^"]*)"/', $line, $m)) continue;
                $ts = strtotime(str_replace('/', ' ', preg_replace('/:/', ' ', $m[2], 1)));
                if ($ts === false || $ts < $cut) continue;
                $path = strtok($m[3], '?');
                if ($m[4] !== '200' || substr($path, -1) !== '/') continue;          // web pages only
                $pages++;
                $ua = $m[6];
                if ($m[5] !== '-' && $m[5] !== '') continue;                          // came from another page: not the pattern
                if (!preg_match('/X11; Linux/', $ua) || !preg_match('/Chrome\//', $ua) || preg_match('/bot|crawl|spider|headless/i', $ua)) continue;
                $total++;
                $ip = $m[1];
                $net = strpos($ip, ':') !== false ? implode(':', array_slice(explode(':', $ip), 0, 3)) : implode('.', array_slice(explode('.', $ip), 0, 3));
                if (!isset($per[$net])) $per[$net] = ['n' => 0, 'ips' => [], 'one' => $ip];
                $per[$net]['n']++; $per[$net]['ips'][$ip] = 1;
                $v = preg_match('/Chrome\/(\d+)/', $ua, $mm) ? 'Chrome ' . $mm[1] : 'Chrome'; $uas[$v] = ($uas[$v] ?? 0) + 1;
            }
            fclose($fh);
            uasort($per, fn($a, $b) => $b['n'] <=> $a['n']);
            $addr = 0; foreach ($per as $x) $addr += count($x['ips']);
            $top = []; $i = 0;
            foreach ($per as $x) {
                if ($i++ >= 40) break;
                $name = @gethostbyaddr($x['one']);
                $owner = ($name && $name !== $x['one']) ? implode('.', array_slice(explode('.', strtolower($name)), -2)) : 'no name on record';
                $row = ['requests' => $x['n'], 'addresses' => count($x['ips']), 'owner' => $owner];
                // Ward, Dec 7 2026: "just get it ... i want it blocked". A network prefix is given only for heavy automated sources
                // (30+ look-alike page loads in a day, which no single visitor makes), so it can be blocked. Never a full address.
                if ($x['n'] >= 30) $row['network'] = array_search($x, $per, true);
                $top[] = $row;
            }
            arsort($uas);
            $d += ['window_hours' => 24, 'all_page_requests' => $pages, 'pattern_requests' => $total, 'pattern_addresses' => $addr, 'pattern_networks' => count($per),
                   'top_networks' => $top, 'browser_versions' => array_slice($uas, 0, 5, true)];
        }
    } catch (Throwable $e) { $d['error'] = substr($e->getMessage(), 0, 120); }
    if (empty($d['log_found'])) {
        // Host log not readable: use the network ranges our own counter notes for scraper look-alikes (see hit.php).
        $site = strpos($host, 'adoption') !== false ? 'adopt' : (strpos($host, 'dayout') !== false ? 'dayout' : 'rescue');
        $per = []; $ver = []; $n = 0; $days = 0;
        $tz = new DateTimeZone('America/Denver');
        foreach ([0, 1] as $back) {
            $f = sdo_private() . "/scraper_nets/$site/" . (new DateTime("-$back day", $tz))->format('Y-m-d') . '.log';
            if (!is_file($f)) continue;
            $days++;
            foreach (file($f, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $line) {
                $x = explode("\t", $line); $per[$x[0]] = ($per[$x[0]] ?? 0) + 1; $n++;
                if (!empty($x[1])) $ver['Chrome ' . $x[1]] = ($ver['Chrome ' . $x[1]] ?? 0) + 1;
            }
        }
        arsort($per); arsort($ver);
        $top = [];
        foreach (array_slice($per, 0, 60, true) as $net => $c) { $row = ['requests' => $c]; if ($c >= 20) $row['network'] = $net; $top[] = $row; }
        $d += ['source' => 'own counter', 'days_read' => $days, 'pattern_requests' => $n, 'pattern_networks' => count($per), 'top_networks' => $top, 'browser_versions' => array_slice($ver, 0, 5, true)];
    }
    @file_put_contents($cache, json_encode(['t' => time(), 'v4' => 1, 'd' => $d]), LOCK_EX);
    return $d;
}

// Click-throughs from the rescue directory (its own site) to rescue groups: website, adoptable-animal list, application,
// phone or email. The donation page, the charity's own site, government look-up pages and our sister sites are not counted.
function sdo_rescue_clicks(): int {
    $n = 0;
    foreach (glob(sdo_private() . '/clicks/rescue/*.log') ?: [] as $f) {
        foreach (file($f, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $line) {
            $x = explode("\t", $line); $o = strtolower($x[4] ?? '');
            if (preg_match('#paylinks\.godaddy\.com|charitygood\.org|\.gov(/|$)|shelterdayout\.com|shelteradoption\.com|chewy\.com|geonames\.org|petinsurancedatabase\.com|furark\.com#', $o)) continue;
            $n++;
        }
    }
    return $n;
}
// Impact tally (aggregates only, no names or contact details): outing requests sent to shelters,
// requests queued for shelters without a program, monthly batch emails delivered, and click-throughs
// from our pages to shelters' own sites, phones and emails.
function sdo_impact_summary(): array {
    $tz = new DateTimeZone('America/Denver');
    $priv = sdo_private();
    $days = [];
    $f = @fopen("$priv/submissions.csv", 'r');
    if ($f) {
        while (($r = fgetcsv($f, null, ",", "\"", "\\")) !== false) {
            if (count($r) < 2) continue;
            try { $d = (new DateTime(str_replace(' UTC', '', $r[0]), new DateTimeZone('UTC')))->setTimezone($tz)->format('Y-m-d'); } catch (Throwable $e) { continue; }
            $kind = $r[1]; $ok = !in_array('FAILED', $r, true);
            $k = ['request' => 'requests_sent', 'request-queued' => 'requests_queued', 'shelter' => 'shelter_forms', 'suggest' => 'suggestions'][$kind] ?? null;
            if ($k && $ok) $days[$d][$k] = ($days[$d][$k] ?? 0) + 1;
        }
        fclose($f);
    }
    foreach (@file("$priv/sent_requests.jsonl", FILE_IGNORE_NEW_LINES) ?: [] as $line) {
        $x = json_decode($line, true); if (!$x || empty($x['sent'])) continue;
        $days[$x['sent']]['queued_requests_delivered'] = ($days[$x['sent']]['queued_requests_delivered'] ?? 0) + 1;
    }
    // Online-vet link clicks (Find a Vet pages), logged apart from shelter click-throughs.
    foreach (['dayout', 'adopt'] as $site) {
        foreach (glob("$priv/clicks_onlinevet/$site/*.log") ?: [] as $file) {
            $d = basename($file, '.log'); if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $d)) continue;
            $n = count(file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: []);
            if ($n) { $days[$d]['onlinevet_clicks'] = ($days[$d]['onlinevet_clicks'] ?? 0) + $n; $days[$d]["onlinevet_from_$site"] = ($days[$d]["onlinevet_from_$site"] ?? 0) + $n; }
        }
    }
    // Pet-insurance guide link clicks (added Nov 30, 2026), logged apart from shelter click-throughs.
    foreach (['dayout', 'adopt'] as $site) {
        foreach (glob("$priv/clicks_insurance/$site/*.log") ?: [] as $file) {
            $d = basename($file, '.log'); if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $d)) continue;
            $n = count(file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: []);
            if ($n) { $days[$d]['insurance_clicks'] = ($days[$d]['insurance_clicks'] ?? 0) + $n; $days[$d]["insurance_from_$site"] = ($days[$d]["insurance_from_$site"] ?? 0) + $n; }
        }
    }
    $shelters = [];
    foreach (['dayout' => '#^/listings/([a-z0-9-]+)/#', 'adopt' => '#^/shelters/([a-z0-9-]+)/#'] as $site => $re) {
        foreach (glob("$priv/clicks/$site/*.log") ?: [] as $file) {
            $d = basename($file, '.log'); if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $d)) continue;
            foreach (file($file, FILE_IGNORE_NEW_LINES) ?: [] as $line) {
                $x = explode("\t", $line); if (count($x) < 4) continue;
                $days[$d]["clicks_from_$site"] = ($days[$d]["clicks_from_$site"] ?? 0) + 1;
                $days[$d]['clicks_' . $x[3]] = ($days[$d]['clicks_' . $x[3]] ?? 0) + 1;
                if (preg_match($re, $x[2], $m)) $shelters[$m[1]] = ($shelters[$m[1]] ?? 0) + 1;
            }
        }
    }
    // Rescue directory (petrescuenearme.com): clicks out to a rescue's own site, animals, application, phone or email.
    // Same exclusions as sdo_rescue_clicks() so the daily bars add up to the number on the impact counter.
    foreach (glob("$priv/clicks/rescue/*.log") ?: [] as $file) {
        $d = basename($file, '.log'); if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $d)) continue;
        foreach (file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $line) {
            $x = explode("\t", $line); $o = strtolower($x[4] ?? '');
            if (preg_match('#paylinks\.godaddy\.com|charitygood\.org|\.gov(/|$)|shelterdayout\.com|shelteradoption\.com|chewy\.com|geonames\.org|petinsurancedatabase\.com|furark\.com#', $o)) continue;
            $days[$d]['clicks_from_rescue'] = ($days[$d]['clicks_from_rescue'] ?? 0) + 1;
        }
    }
    ksort($days); arsort($shelters);
    $tot = []; $daily = [];
    foreach ($days as $d => $x) { foreach ($x as $k => $v) $tot[$k] = ($tot[$k] ?? 0) + $v; $daily[] = ['date' => $d] + $x; }
    // Sanity check on outing requests (counts only, nothing that identifies a person): a wave of form spam would show
    // as many requests from few senders, or many to one shelter, or all in one hour.
    $chk = [];
    $f = @fopen("$priv/submissions.csv", 'r');
    if ($f) {
        while (($r = fgetcsv($f, null, ",", "\"", "\\")) !== false) {
            if (count($r) < 6 || !in_array($r[1], ['request', 'request-queued'], true)) continue;
            try { $dt = (new DateTime(str_replace(' UTC', '', $r[0]), new DateTimeZone('UTC')))->setTimezone($tz); } catch (Throwable $e) { continue; }
            $d = $dt->format('Y-m-d'); $c = &$chk[$d];
            $c['n'] = ($c['n'] ?? 0) + 1; $c['listings'][$r[2]] = 1; $c['senders'][strtolower(trim($r[5]))] = 1; $c['names'][strtolower(trim($r[4]))] = 1;
            $dom = strtolower(substr(strrchr($r[5], '@') ?: '@none', 1)); $c['domains'][$dom] = ($c['domains'][$dom] ?? 0) + 1;
            $h = $dt->format('H'); $c['by_hour'][$h] = ($c['by_hour'][$h] ?? 0) + 1;
            if (in_array('FAILED', $r, true)) $c['failed'] = ($c['failed'] ?? 0) + 1;
            unset($c);
        }
        fclose($f);
    }
    ksort($chk); $check = [];
    foreach (array_slice($chk, -4, null, true) as $d => $c) {
        arsort($c['domains']); ksort($c['by_hour']);
        $check[$d] = ['requests' => $c['n'], 'different_shelters' => count($c['listings']), 'different_senders' => count($c['senders']), 'different_names' => count($c['names']),
                      'failed' => $c['failed'] ?? 0, 'sender_email_domains' => array_slice($c['domains'], 0, 6, true), 'by_hour' => $c['by_hour']];
    }
    return ['since_launch' => $tot, 'daily' => $daily, 'top_shelters_by_clicks' => array_slice($shelters, 0, 25, true), 'shelters_clicked' => count($shelters), 'requests_check' => $check,
            'social_memory' => array_map(function ($site) use ($priv) { $j = json_decode((string)@file_get_contents("$priv/social_state_$site.json"), true) ?: []; $c = array_count_values($j['photos'] ?? []);
                return ['day' => $j['day'] ?? null, 'photos_remembered' => count($j['photos'] ?? []), 'repeats' => count(array_filter($c, fn($n) => $n > 1)), 'today' => basename((string)($j['img'] ?? ''))]; }, ['dayout' => 'dayout', 'adopt' => 'adopt']), 'requests_retry' => ['waiting' => count(@file("$priv/retry_requests.jsonl", FILE_SKIP_EMPTY_LINES) ?: []), 'items' => array_map(function ($l) { $x = json_decode((string)$l, true) ?: []; $to = (array)($x['to'] ?? []); return ['listing' => (string)($x['listing'] ?? ''), 'tries' => (int)($x['tries'] ?? 0), 'first' => (string)($x['first'] ?? ''), 'addresses' => count($to), 'valid_addresses' => count(array_filter($to, fn($e) => filter_var($e, FILTER_VALIDATE_EMAIL))), 'name_punctuation' => implode('', array_unique(str_split(preg_replace('/[A-Za-z0-9 ]/', '', preg_replace('/[^\x20-\x7E]/', '~', (string)($x['name'] ?? '')))))), 'address_domains' => array_values(array_map(fn($e) => substr((string)strrchr((string)$e, '@'), 1), $to))]; }, array_slice(@file("$priv/retry_requests.jsonl", FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [], 0, 20)), 'log_tail' => array_slice(@file("$priv/retry.log", FILE_IGNORE_NEW_LINES) ?: [], -14)]];
}

// Where real visitors (bots removed) came from, per day: each visitor counted once a day, under the
// source of their first visit that day. "direct" = no referring site (typed, bookmark, app, email).
function sdo_source_name(string $ref): string {
    if ($ref === '') return 'direct';
    $map = [
        'google' => '/(^|\.)google\./', 'bing' => '/(^|\.)bing\.com$/', 'duckduckgo' => '/duckduckgo\.com$/',
        'yahoo' => '/(^|\.)yahoo\./', 'other search' => '/(ecosia|brave|startpage|yandex|baidu|kagi|aol|ask)\./',
        'chatgpt / AI' => '/(chatgpt|openai|perplexity|gemini|copilot|claude|you)\.(com|ai)$/',
        'facebook' => '/(^|\.)(facebook\.com|fb\.com|fb\.me)$/', 'instagram' => '/(^|\.)instagram\.com$/',
        'x / twitter' => '/(^|\.)(t\.co|twitter\.com|x\.com)$/', 'reddit' => '/(^|\.)reddit\.com$/',
        'pinterest' => '/(^|\.)pinterest\./', 'tiktok' => '/(^|\.)tiktok\.com$/', 'nextdoor' => '/(^|\.)nextdoor\.com$/',
        'linkedin' => '/(^|\.)(linkedin\.com|lnkd\.in)$/', 'youtube' => '/(^|\.)youtube\.com$/',
        'email' => '/(mail\.google|outlook\.|mail\.yahoo|webmail)/',
        'sister site' => '/^(shelterdayout|shelteradoption)\.com$/',
    ];
    foreach ($map as $name => $re) if (preg_match($re, $ref)) return $name;
    return 'other sites';
}
// "Real visitor" lines of one day's log with scraper traffic taken out. A scraper runs a real browser and clicks, so it
// passes the people test; it is recognised by (1) one network source showing up as 15 or more different "visitors" in
// a day, or (2) a known burst listed in $bursts (found by hand from the hour/page/browser breakdown).
// Returns [kept lines (already split), number of scraper lines removed].
function sdo_people_lines(string $key, string $f): array {
    static $cache = [];
    if (isset($cache[$f])) return $cache[$f];
    $bursts = [   // site, day, from, to (Mountain time), page sections. Nov 30 2026: ~1,800 single-page desktop visits in 4 hours, rotating browser names.
        ['adopt', '2026-11-30', '19:30:00', '23:59:59', '~^/(shelters|badge)/~'],
        ['dayout', '2026-11-30', '18:30:00', '21:59:59', '~^/listings/~'],
    ];
    $d = basename($f, '.log'); $rows = []; $per = [];
    foreach (file($f, FILE_IGNORE_NEW_LINES) ?: [] as $line) {
        $x = explode("\t", $line); if (count($x) < 5) continue;
        $rows[] = $x; if (!empty($x[6])) $per[$x[6]][$x[1]] = 1;
    }
    $views = []; foreach ($rows as $x) $views[$x[1]] = ($views[$x[1]] ?? 0) + 1;
    // Automatic burst rule (Dec 2 2026): the scraper comes back in waves from ever-changing addresses, so no single
    // source reaches 15. Its visits are all alike: no referrer, desktop, one page only. 12 or more of those inside
    // one 10-minute window is not something real visitors do on these sites, so that window's look-alikes are removed.
    $win = [];
    foreach ($rows as $x) {
        if ($x[3] === '' && $x[4] === 'd' && $views[$x[1]] === 1) { $w = substr($x[0], 0, 4); $win[$w] = ($win[$w] ?? 0) + 1; }
    }
    // Slow-drip rule (Dec 5 2026): the same scraper now paces itself under the burst rule (about 25 an hour, all day
    // and night). Its look-alike visits all report desktop Chrome on Linux, which few real visitors use. 25 or more of
    // those in one day is the scraper, so that day's Linux look-alikes are removed.
    $lin = 0;
    foreach ($rows as $x) { if ($x[3] === '' && $x[4] === 'd' && $views[$x[1]] === 1 && ($x[5] ?? '') === 'Chrome Linux') $lin++; }
    $keep = []; $bad = 0;
    foreach ($rows as $x) {
        $scr = !empty($x[6]) && count($per[$x[6]]) >= 15;
        if (!$scr && $lin >= 25 && $x[3] === '' && $x[4] === 'd' && $views[$x[1]] === 1 && ($x[5] ?? '') === 'Chrome Linux') $scr = true;
        if (!$scr && $x[3] === '' && $x[4] === 'd' && $views[$x[1]] === 1 && ($win[substr($x[0], 0, 4)] ?? 0) >= 12) $scr = true;
        if (!$scr) foreach ($bursts as $b) {
            if ($b[0] === $key && $b[1] === $d && $x[0] >= $b[2] && $x[0] <= $b[3] && $x[3] === '' && $x[4] === 'd' && $views[$x[1]] === 1 && preg_match($b[4], $x[2])) { $scr = true; break; }
        }
        if ($scr) $bad++; else $keep[] = $x;
    }
    // Linux-share rule (Dec 13 2026): some automated visitors arrive WITH a search referrer, so the rules above miss them
    // (20 on the rescue site's launch night, one page each, all desktop Chrome on Linux). Real desktop-Linux visitors are
    // a few in a hundred. When one-page desktop Chrome-on-Linux visitors number 8 or more in a day AND are a fifth or more
    // of that day's remaining visitors, they are removed. Chromebooks are logged as ChromeOS from this date, so they are
    // never caught by this rule going forward.
    $kv = []; $kl = 0;
    foreach ($keep as $x) $kv[$x[1]] = 1;
    foreach ($keep as $x) { if ($x[4] === 'd' && $views[$x[1]] === 1 && ($x[5] ?? '') === 'Chrome Linux') $kl++; }
    if ($kl >= 8 && $kl * 5 >= count($kv)) {
        $k2 = [];
        foreach ($keep as $x) { if ($x[4] === 'd' && $views[$x[1]] === 1 && ($x[5] ?? '') === 'Chrome Linux') $bad++; else $k2[] = $x; }
        $keep = $k2;
    }
    return $cache[$f] = [$keep, $bad];
}
// Counts only (no visitor ids): what the last 3 days of "real visitor" hits look like, to spot a crawler that
// slipped past the bot filter. By hour, top pages (query strings dropped), browser/system and device.
function sdo_diag(string $key): array {
    $out = [];
    $files = glob(sdo_private() . "/hits_people/$key/*.log") ?: []; sort($files);
    foreach (array_slice($files, -3) as $f) {
        $d = basename($f, '.log'); $h = []; $p = []; $b = []; $dv = []; $seen = []; $views = [];
        [$rows, $bad] = sdo_people_lines($key, $f);
        foreach ($rows as $x) {
            $views[$x[1]] = ($views[$x[1]] ?? 0) + 1;
            if (isset($seen[$x[1]])) continue; $seen[$x[1]] = 1;
            $hr = substr($x[0], 0, 2); $h[$hr] = ($h[$hr] ?? 0) + 1;
            $path = preg_replace('~^(/[^/?]*/?)[^?]*~', '$1', strtok($x[2], '?')) . (strpos($x[2], '?') !== false ? '?' : '');
            $p[$path] = ($p[$path] ?? 0) + 1;
            $bb = $x[5] ?? '?'; $b[$bb] = ($b[$bb] ?? 0) + 1; $dv[$x[4]] = ($dv[$x[4]] ?? 0) + 1;
        }
        ksort($h); arsort($p); arsort($b); arsort($dv);
        $one = count(array_filter($views, fn($n) => $n === 1));
        $out[$d] = ['scraper_visits_removed' => $bad, 'visitors' => count($seen), 'one_page_visitors' => $one, 'by_hour' => $h, 'first_page_section' => array_slice($p, 0, 12, true),
                    'browser_system' => array_slice($b, 0, 10, true), 'device' => $dv];
    }
    return $out;
}
function sdo_sources(string $key): array {
    $days = []; $others = [];
    foreach (glob(sdo_private() . "/hits_people/$key/*.log") ?: [] as $f) {
        $d = basename($f, '.log'); if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $d)) continue;
        $seen = [];
        foreach (sdo_people_lines($key, $f)[0] as $x) {
            if (isset($seen[$x[1]])) continue;
            $seen[$x[1]] = 1; $src = sdo_source_name($x[3]);
            $days[$d][$src] = ($days[$d][$src] ?? 0) + 1;
            if ($src === 'other sites') $others[$x[3]] = ($others[$x[3]] ?? 0) + 1;
        }
    }
    ksort($days); arsort($others); $tot = [];
    foreach ($days as $x) foreach ($x as $k => $v) $tot[$k] = ($tot[$k] ?? 0) + $v;
    arsort($tot);
    return ['since_launch' => $tot, 'daily' => $days, 'other_sites' => array_slice($others, 0, 20, true)];
}

// AI crawler requests per day per site, counted from the server's own access logs (Jan 2, 2027). AI crawlers do not run
// the page counter's JavaScript, so this is the only way to see them. Reads only new bytes since the last call and keeps
// daily counts (no addresses, no paths) in sdo_private/ai_crawl.json for 90 days.
function sdo_ai_crawlers(): array {
    $priv = sdo_private(); $home = dirname($priv); $dir = "$home/access-logs";
    $bots = ['GPTBot' => 'GPTBot', 'OAI-SearchBot' => 'OAI-SearchBot', 'ChatGPT-User' => 'ChatGPT-User', 'ClaudeBot' => 'ClaudeBot',
             'Claude-SearchBot' => 'Claude-SearchBot', 'Claude-User' => 'Claude-User', 'PerplexityBot' => 'PerplexityBot', 'Perplexity-User' => 'Perplexity-User',
             'meta-externalagent' => 'meta-externalagent', 'Applebot' => 'Applebot', 'Amazonbot' => 'Amazonbot', 'DuckAssistBot' => 'DuckAssistBot',
             'Bytespider' => 'Bytespider', 'CCBot' => 'CCBot', 'Googlebot' => 'Googlebot', 'bingbot' => 'bingbot'];
    $sites = ['shelterdayout', 'shelteradoption', 'petrescuenearme', 'petinsurancedatabase', 'petinsuranceforcats', 'lowcostvetnearme', 'furark'];
    $sf = "$priv/ai_crawl.json";
    $st = json_decode((string)@file_get_contents($sf), true) ?: ['files' => [], 'days' => []];
    $files = is_dir($dir) ? (glob("$dir/*") ?: []) : [];
    $seen = []; $budget = 40 * 1024 * 1024;
    $mon = ['Jan'=>'01','Feb'=>'02','Mar'=>'03','Apr'=>'04','May'=>'05','Jun'=>'06','Jul'=>'07','Aug'=>'08','Sep'=>'09','Oct'=>'10','Nov'=>'11','Dec'=>'12'];
    foreach ($files as $f) {
        $name = basename($f); $site = null;
        foreach ($sites as $k) { if (stripos($name, $k) === 0 || stripos($name, $k . '.') !== false) { $site = $k; break; } }
        $seen[] = $name;
        if (!$site || !is_file($f) || substr($name, -3) === '.gz') continue;
        $size = filesize($f); $ino = fileinode($f); $prev = $st['files'][$name] ?? ['ino' => 0, 'off' => 0];
        $off = ($prev['ino'] === $ino && $prev['off'] <= $size) ? $prev['off'] : 0;
        if ($size - $off > $budget) $off = max($off, $size - $budget);
        $h = @fopen($f, 'r'); if (!$h) continue;
        fseek($h, $off);
        while (($line = fgets($h)) !== false) {
            if (substr($line, -1) !== "\n") break;            // partial last line: read it next time
            $off += strlen($line);
            if (!preg_match('~\[(\d\d)/(\w{3})/(\d{4}):~', $line, $m)) continue;
            $ua = ''; if (preg_match('~"([^"]*)"\s*$~', $line, $u)) $ua = $u[1];
            foreach ($bots as $k => $needle) {
                if (stripos($ua, $needle) !== false) {
                    if ($k === 'Applebot' && stripos($ua, 'Applebot-Extended') !== false) { }
                    $d = $m[3] . '-' . ($mon[$m[2]] ?? '00') . '-' . $m[1];
                    $st['days'][$d][$site][$k] = ($st['days'][$d][$site][$k] ?? 0) + 1;
                    break;
                }
            }
        }
        fclose($h);
        $budget -= max(0, $off - ($prev['off'] ?? 0));
        $st['files'][$name] = ['ino' => $ino, 'off' => $off];
    }
    ksort($st['days']); $st['days'] = array_slice($st['days'], -90, null, true);
    @file_put_contents($sf, json_encode($st), LOCK_EX);
    $logs = "$home/logs";
    return ['log_dir_found' => is_dir($dir), 'log_files' => array_slice($seen, 0, 60), 'days' => $st['days'],
            'diag' => ['home' => basename($home), 'access_logs_is_link' => is_link($dir), 'access_logs_target' => @readlink($dir) ?: '', 'open_basedir' => (string)ini_get('open_basedir'),
                       'logs_dir' => is_dir($logs), 'logs_files' => array_slice(array_map('basename', glob("$logs/*") ?: []), 0, 40),
                       'home_entries' => array_slice(array_map('basename', glob("$home/*") ?: []), 0, 40)]];
}
