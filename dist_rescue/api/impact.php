<?php
@ini_set('display_errors', '0');
// Public counter for the home page: how many people ALL our sites (this rescue directory, ShelterDayOut and ShelterAdoption)
// have sent on to a shelter or rescue group since launch. One number only, no names or details. Cached for 10 minutes.
require __DIR__ . '/_lib.php';
header('Content-Type: application/json; charset=utf-8'); header('X-Robots-Tag: noindex'); header('Cache-Control: public, max-age=600');
$cache = sdo_private() . '/impact_count_all.json';
$c = json_decode((string)@file_get_contents($cache), true);
if (!is_array($c) || ($c['t'] ?? 0) < time() - 600) {
    try {
        require __DIR__ . '/_traffic.php';
        $s = sdo_impact_summary()['since_launch'] ?? [];
        $n = (int)($s['clicks_from_dayout'] ?? 0) + (int)($s['clicks_from_adopt'] ?? 0) + (int)($s['requests_sent'] ?? 0) + (int)($s['queued_requests_delivered'] ?? 0)
            + sdo_rescue_clicks();
        $c = ['t' => time(), 'n' => max($n, (int)($c['n'] ?? 0))];   // never show a number lower than one already shown
        @file_put_contents($cache, json_encode($c), LOCK_EX);
    } catch (Throwable $e) { $c = ['n' => (int)($c['n'] ?? 0)]; }
}
echo json_encode(['n' => (int)$c['n']]);
