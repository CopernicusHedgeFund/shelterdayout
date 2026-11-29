<?php
@ini_set('display_errors', '0');
// Daily social feed (RSS) for dlvr.it, which posts each new item to Facebook, Instagram and LinkedIn.
// One new post per day, picked from assets/social.json (written by the build): a featured day-out program on
// ShelterDayOut, an upcoming adoption event on ShelterAdoption. Nothing to maintain: the feed changes on its own.
require __DIR__ . '/_lib.php';
$site = sdo_site();
$base = $site === 'adopt' ? 'https://shelteradoption.com' : 'https://shelterdayout.com';
$brand = $site === 'adopt' ? 'ShelterAdoption' : 'ShelterDayOut';
$posts = json_decode((string)@file_get_contents(dirname(__DIR__) . '/assets/social.json'), true) ?: [];
$tz = new DateTimeZone('America/Denver');
$items = [];
for ($back = 0; $back < 7 && $posts; $back++) {
    $d = new DateTime("today -$back days", $tz); $d->setTime(10, 0);
    $n = intdiv($d->getTimestamp(), 86400);
    if ($site === 'adopt') {
        // an event 3 to 14 days after the post date, so people have time to plan
        $lo = (clone $d)->modify('+3 days')->format('Y-m-d'); $hi = (clone $d)->modify('+14 days')->format('Y-m-d');
        $pool = array_values(array_filter($posts, fn($p) => ($p['date'] ?? '') >= $lo && ($p['date'] ?? '') <= $hi));
        if (!$pool) continue;
        $p = $pool[($n * 7919) % count($pool)];
    } else {
        $p = $posts[($n * 7919) % count($posts)];
    }
    $sep = strpos($p['link'], '?') === false ? '?' : '&';
    $link = $p['link'] . $sep . 'utm_source=social&utm_medium=dlvrit';
    $items[] = ['title' => $p['title'], 'desc' => $p['text'] . ' ' . $p['link'] . "\n\n" . ($p['tags'] ?? ''), 'link' => $link,
                'img' => $p['img'], 'guid' => $p['id'] . '@' . $d->format('Y-m-d'), 'date' => $d->format(DATE_RSS)];
}
header('Content-Type: application/rss+xml; charset=utf-8'); header('Cache-Control: public, max-age=1800'); header('X-Robots-Tag: noindex');
$x = fn($s) => htmlspecialchars((string)$s, ENT_XML1 | ENT_QUOTES, 'UTF-8');
echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n"
   . '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>'
   . '<title>' . $x($brand) . '</title><link>' . $base . '/</link><description>' . $x($brand . ': one shelter story a day') . '</description><language>en-us</language>';
foreach ($items as $i) {
    echo '<item><title>' . $x($i['title']) . '</title><link>' . $x($i['link']) . '</link><guid isPermaLink="false">' . $x($i['guid']) . '</guid>'
       . '<pubDate>' . $i['date'] . '</pubDate><description>' . $x($i['desc']) . '</description>'
       . '<enclosure url="' . $x($i['img']) . '" type="image/png" length="0"/><media:content url="' . $x($i['img']) . '" medium="image" type="image/png"/></item>';
}
echo '</channel></rss>';
