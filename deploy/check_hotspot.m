// Mac only. Query the scoreboard SSID without joining or listing networks.
#import <CoreWLAN/CoreWLAN.h>
#import <Foundation/Foundation.h>

// Decode only the advertised authentication suites and PMF flags of the
// matching hotspot's public RSN element. Do not retain any network identifiers.
static void reportRSN(NSData *elements) {
    const uint8_t *p = elements.bytes;
    NSUInteger n = elements.length;
    while (n >= 2 && p[1] <= n - 2) {
        NSUInteger size = p[1];
        if (p[0] == 48 && size >= 10) {
            const uint8_t *r = p + 2;
            NSUInteger off = 8 + 4 * (r[6] + 256 * r[7]);
            if (off + 2 > size) break;
            NSUInteger count = r[off] + 256 * r[off+1];
            off += 2;
            if (!count || off + count * 4 > size) break;
            printf("RSN authentication suites:");
            for (NSUInteger i=0; i<count; i++,off+=4) {
                if (!memcmp(r+off, "\x00\x0f\xac", 3)) printf(" %u", r[off+3]);
                else printf(" other");
            }
            if (off + 2 <= size) printf(" PMF capable=%d required=%d", !!(r[off]&128), !!(r[off]&64));
            puts("");
            return;
        }
        n -= size + 2;
        p += size + 2;
    }
    puts("RSN data unavailable");
}
int main(void) {
    @autoreleasepool {
        CWInterface *wifi = CWWiFiClient.sharedWiFiClient.interface;
        if (!wifi || !wifi.powerOn) {
            puts("Wi-Fi unavailable");
            return 1;
        }
        NSError *error = nil;
        NSSet<CWNetwork *> *matches =
            [wifi scanForNetworksWithName:@"PADEL-SCORE" error:&error];
        if (error || !matches) {
            printf("CoreWLAN unavailable (%ld)\n", (long)error.code);
            return 1;
        }
        if (matches.count != 1) {
            puts(matches.count ? "Ambiguous match" : "No visible match");
            return 2;
        }
        CWNetwork *ap = matches.anyObject;
        if (ap.ssid.length && ![ap.ssid isEqualToString:@"PADEL-SCORE"]) {
            puts("Unexpected SSID");
            return 2;
        }
        printf("Targeted match, name %s, channel %ld: WPA2 personal=%d WPA3 personal=%d WPA3 transition=%d\n",
               ap.ssid.length ? "verified" : "redacted", (long)ap.wlanChannel.channelNumber,
               [ap supportsSecurity:kCWSecurityWPA2Personal],
               [ap supportsSecurity:kCWSecurityWPA3Personal],
               [ap supportsSecurity:kCWSecurityWPA3Transition]);
        if (ap.wlanChannel.channelNumber == 6) reportRSN(ap.informationElementData);
    }
    return 0;
}
