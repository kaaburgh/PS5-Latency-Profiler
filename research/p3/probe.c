/* Original compile-only probe; no platform APIs, runtime or SDK headers. */
_Static_assert(sizeof(unsigned long long) == 8, "64-bit integer required");
_Static_assert(sizeof(void *) == 8, "64-bit pointers required");

unsigned long long synthetic_probe(unsigned long long x) {
    return (x ^ 0x13579bdf2468ace0ULL) + 1ULL;
}
