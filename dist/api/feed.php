<?php
@ini_set('display_errors', '0');
// Daily social feed (RSS) for dlvr.it, which posts each new item to Facebook and Instagram.
// Exactly ONE item: today's post. The build writes assets/social.json (a rotating schedule of post types, the
// spotlights and the evergreen captions, and the list of free Pexels photos). The picture is a plain photo with
// no text on it; everything is in the caption. Nothing to maintain: the item changes on its own each morning.
require __DIR__ . '/_lib.php';
$site = sdo_site();
$base = $site === 'adopt' ? 'https://shelteradoption.com' : 'https://shelterdayout.com';
$brand = $site === 'adopt' ? 'Shelter Adoption' : 'Shelter Day Out';
$s = json_decode((string)@file_get_contents(dirname(__DIR__) . '/assets/social.json'), true) ?: [];
$tz = new DateTimeZone('America/Denver');
// a new post appears at 9:00 am Mountain; before that the feed still shows yesterday's (already posted) one
$d = new DateTime('now -9 hours', $tz); $d->setTime(9, 0);
$n = intdiv($d->getTimestamp() + $tz->getOffset($d), 86400);
$item = null;
// Today's post is chosen once and remembered, so a site update during the day can never swap it for a different
// one (that made a second post go out with the same photo). The memory also keeps the recent photos and
// shelters so they are not repeated back to back.
$day = $d->format('Y-m-d');
$stFile = sdo_private() . "/social_state_$site.json";
$st = json_decode((string)@file_get_contents($stFile), true) ?: [];
$fixed = ($st['day'] ?? '') === $day && !empty($st['item']);
if ($fixed) $item = $st['item'];
$sched = $s['schedule'] ?? [];
if (!$fixed && $sched) {
    $L = count($sched); $pos = $n % $L; $type = $sched[$pos]; $round = intdiv($n, $L);
    $off = $site === 'adopt' ? 3 : 0; // so the two accounts don't post the same caption on the same day
    $spots = $s['spots'] ?? [];
    if ($type === 'spot' && $site === 'adopt') {
        $lo = (clone $d)->modify('+3 days')->format('Y-m-d'); $hi = (clone $d)->modify('+14 days')->format('Y-m-d');
        $spots = array_values(array_filter($spots, fn($p) => ($p['date'] ?? '') >= $lo && ($p['date'] ?? '') <= $hi));
    }
    if ($type === 'spot' && $spots) {
        $recent = array_flip($st['ids'] ?? []);
        $fresh = array_values(array_filter($spots, fn($p) => !isset($recent[$p['id'] ?? ''])));
        if ($fresh) $spots = $fresh;
        $item = $spots[($n * 7919) % count($spots)];
    } else {
        if ($type === 'spot') $type = 'funny';
        $pool = $s['evergreen'][$type] ?? [];
        if (!$pool) { foreach ($s['evergreen'] ?? [] as $v) { if ($v) { $pool = $v; break; } } }
        // walk through each category in order, so a caption doesn't repeat until all of them have run
        if ($pool) $item = $pool[($round * 2 + $pos + $off) % count($pool)];
    }
}
$items = [];
if ($item) {
    // Photos posted before the feed kept a memory of what it had used (Nov 29-30, 2026). Never post them again.
    $retired = ['dog-27176310.jpg'];
    $photos = array_values(array_diff($s['photos'] ?? [], $retired));
    $kind = $item['kind'] ?? 'any';
    $pick = array_values(array_filter($photos, fn($f) => $kind === 'any' || strncmp($f, $kind . '-', strlen($kind) + 1) === 0));
    if (!$pick) $pick = $photos;
    if ($fixed && !empty($st['img'])) {
        $img = $st['img'];
    } else {
        // never a photo this account has posted before. New photos are added every quarter
        // (tools/photo_refill.md). Only if every photo of the kind is used up: the one posted longest ago.
        $usedP = $st['photos'] ?? [];
        $left = array_values(array_diff($pick, $usedP));
        if (!$left) $left = array_values(array_diff($photos, $usedP));
        if ($left) {
            $file = $left[($n * 31 + 7 + ($site === 'adopt' ? 5 : 0)) % count($left)];
        } else {
            $file = '';
            foreach ($usedP as $u) { if (in_array($u, $pick, true)) { $file = $u; break; } }
            if ($file === '' && $pick) $file = $pick[0];
            $usedP = array_values(array_diff($usedP, [$file]));
        }
        $img = $file ? $base . '/assets/social/' . $file : $base . '/og.png';
        $st = ['day' => $day, 'item' => $item, 'img' => $img,
               'photos' => array_slice(array_merge($usedP, $file ? [$file] : []), -20000),
               'ids' => array_slice(array_merge($st['ids'] ?? [], [$item['id'] ?? '']), -120)];
        @file_put_contents($stFile, json_encode($st, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), LOCK_EX);
    }
    $text = trim(preg_replace('/\s+/', ' ', $item['text'] ?? ''));
    $link = $item['link'] ?? ($base . '/');
    $sep = strpos($link, '?') === false ? '?' : '&';
    // hashtags on every post: the brand tag first, then the post's own tags, then a few general rescue tags
    $brandTags = $site === 'adopt' ? ['#shelteradoption', '#adoptdontshop', '#adoptashelterpet', '#rescuepets', '#shelterpets']
                                   : ['#shelterdayout', '#dogdayout', '#shelterdogs', '#rescuedogs', '#adoptdontshop'];
    $tags = [];
    foreach (array_merge([$brandTags[0]], preg_split('/\s+/', trim($item['tags'] ?? '')), array_slice($brandTags, 1), ['#charitygood']) as $t) {
        if ($t !== '' && $t[0] === '#' && !in_array(strtolower($t), array_map('strtolower', $tags))) $tags[] = $t;
    }
    $tagLine = implode(' ', array_slice($tags, 0, 9));
    $items[] = ['title' => $text . "\n\n" . $tagLine, 'desc' => $text . "\n\n" . $tagLine, 'link' => $link . $sep . 'utm_source=social&utm_medium=dlvrit&utm_content=' . $d->format('Ymd') . 'b',
                'img' => $img, 'guid' => ($item['id'] ?? 'post') . '@' . $d->format('Y-m-d') . '/2', 'date' => $d->format(DATE_RSS)];
}
header('Content-Type: application/rss+xml; charset=utf-8'); header('Cache-Control: public, max-age=1800'); header('X-Robots-Tag: noindex');
$x = fn($v) => htmlspecialchars((string)$v, ENT_XML1 | ENT_QUOTES, 'UTF-8');
echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n"
   . '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>'
   . '<title>' . $x($brand) . '</title><link>' . $base . '/</link><description>' . $x($brand . ': one post a day') . '</description><language>en-us</language>';
foreach ($items as $i) {
    echo '<item><title>' . $x($i['title']) . '</title><link>' . $x($i['link']) . '</link><guid isPermaLink="false">' . $x($i['guid']) . '</guid>'
       . '<pubDate>' . $i['date'] . '</pubDate><description>' . $x($i['desc']) . '</description>'
       . '<enclosure url="' . $x($i['img']) . '" type="image/jpeg" length="0"/><media:content url="' . $x($i['img']) . '" medium="image" type="image/jpeg"/></item>';
}
echo '</channel></rss>';
