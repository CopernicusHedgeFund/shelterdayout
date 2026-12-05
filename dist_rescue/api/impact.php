<?php
@ini_set('display_errors', '0');
// Public counter for the home page: how many times visitors went on from this site to a rescue group
// (its website, adoptable-animal list, application, phone or email). One number only. Cached for 10 minutes.
require __DIR__ . '/_lib.php';
header('Content-Type: application/json; charset=utf-8'); header('X-Robots-Tag: noindex'); header('Cache-Control: public, max-age=600');
$cache = sdo_private() . '/impact_count_rescue.json';
$c = json_decode((string)@file_get_contents($cache), true);
if (!is_array($c) || ($c['t'] ?? 0) < time() - 600) {
    $n = 0;
    foreach (glob(sdo_private() . '/clicks/rescue/*.log') ?: [] as $f) {
        foreach (file($f, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $line) {
            $x = explode("	", $line); $o = strtolower($x[4] ?? '');
            // not a rescue: the donation page, the charity's own site, and government look-up pages
            if (preg_match('#paylinks\.godaddy\.com|charitygood\.org|\.gov(/|$)|shelterdayout\.com|shelteradoption\.com#', $o)) continue;
            $n++;
        }
    }
    $c = ['t' => time(), 'n' => max($n, (int)($c['n'] ?? 0))];   // never show a number lower than one already shown
    @file_put_contents($cache, json_encode($c), LOCK_EX);
}
echo json_encode(['n' => (int)$c['n']]);
