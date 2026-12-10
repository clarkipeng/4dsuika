#pragma once
// What a merge sets off on the HUD, as plain state the game draws:
//  - a "+N" that pops at the merge, then flies into the score; the score counts up only when it lands.
//    A chain adds into the "+N" still hovering, which grows and pops with each merge,
//  - sparks thrown from the merge,
//  - the evolution wheel spun like a slot reel to the fruit the merge made: it ticks past each slot,
//    clunks to a stop on it, holds it lit, then turns back to the held fruit.
// Screen space throughout (pixels, +y down). Physics and scoring are untouched: the score shown is the
// solver's total minus the points still in flight.

#include <glm/glm.hpp>
#include <algorithm>
#include <cmath>
#include <random>
#include <vector>

class MergeFx {
public:
    struct Popup { glm::vec2 from; int points; int fruit; float age; float scale; float bump; };
    struct Spark { glm::vec2 p, v; int colour; float age, life, size; };

    static constexpr float kPopSeconds = 0.45f;   // the "+N" pops and rises at the merge
    static constexpr float kFlySeconds = 0.4f;    // then flies into the score
    static constexpr float kSpinBase = 0.5f, kSpinPerTurn = 0.3f, kHoldSeconds = 0.7f;
    static constexpr float kSlotDeg = 30.0f;

    // `pointerDeg`: where the wheel's pointer is (screen degrees); slot i sits at angle + i * kSlotDeg.
    explicit MergeFx(float pointerDeg) : pointer(pointerDeg) {}

    const std::vector<Popup>& popups() const { return pops; }
    const std::vector<Spark>& sparks() const { return sparkList; }
    int landed() const { return landedNow; }          // popups that reached the score this frame
    int pointsInFlight() const { int n = 0; for (const Popup& p : pops) n += p.points; return n; }

    // A merge at `at` (pixels) by a fruit `px` pixels in radius, making `fruit`, worth `points`.
    void merge(glm::vec2 at, float px, int fruit, int points, int combo) {
        const int chain = std::min(combo - 1, 4);
        const float scale = 1.0f + 0.08f * float(std::min(fruit, 10)) + 0.12f * float(chain);
        if (combo >= 2 && !pops.empty() && pops.back().age < kPopSeconds) {   // the chain's "+N" grows in place
            Popup& p = pops.back();
            p.points += points;
            p.fruit = std::max(p.fruit, fruit);
            p.scale = std::max(p.scale, scale);
            p.age = std::min(p.age, kPopSeconds * 0.5f);   // it keeps hovering while the chain runs
            p.bump = 1.0f;
        } else {
            pops.push_back({at, points, fruit, 0.0f, scale, 0.0f});
        }
        std::uniform_real_distribution<float> U(0.0f, 1.0f);
        const int n = 8 + 2 * fruit + 3 * chain;
        for (int i = 0; i < n; ++i) {
            const float a = 6.2831853f * (float(i) + U(rng)) / float(n);
            const glm::vec2 dir(std::cos(a), std::sin(a) * 0.8f - 0.45f);   // a fountain: thrown up more than down
            const float speed = (260.0f + 220.0f * U(rng)) * (1.0f + 0.05f * float(fruit));
            sparkList.push_back({at + dir * px * 0.35f, dir * speed, i % 4, 0.0f, 0.45f + 0.35f * U(rng), 2.5f + 2.5f * U(rng)});
        }
        spin(fruit, combo);
    }

    // Advance by dt with `heldAngle` the wheel angle that puts the held fruit on the pointer.
    // Returns how many slots the reel ticked past (one click each).
    int update(float dt, float heldAngle) {
        for (Popup& p : pops) { p.age += dt; p.bump = std::max(0.0f, p.bump - dt * 5.0f); }
        const auto done = std::remove_if(pops.begin(), pops.end(), [](const Popup& p) { return p.age >= kPopSeconds + kFlySeconds; });
        landedNow = int(pops.end() - done);
        pops.erase(done, pops.end());
        for (Spark& s : sparkList) { s.age += dt; s.v.y += 900.0f * dt; s.v *= std::exp(-1.8f * dt); s.p += s.v * dt; }
        sparkList.erase(std::remove_if(sparkList.begin(), sparkList.end(), [](const Spark& s) { return s.age >= s.life; }), sparkList.end());
        return turnReel(dt, heldAngle);
    }

    // A new game or a jump in state: nothing in flight, the reel on the held fruit.
    void reset(float heldAngle) {
        pops.clear(); sparkList.clear(); landedNow = 0;
        phase = Phase::Follow; reelAngle = heldAngle; lit = -1; best = -1;
    }

    // ---- the reel, for the wheel to draw ----
    float angle() const { return reelAngle; }
    int litFruit() const { return lit; }               // the slot it landed on, while it holds (else -1)
    float litAge() const { return phase == Phase::Hold ? holdAge : 0.0f; }
    bool litIsNewBest() const { return litBest; }

private:
    enum class Phase { Follow, Spin, Hold };
    const float pointer;
    std::mt19937 rng{7};
    std::vector<Popup> pops;
    std::vector<Spark> sparkList;
    int landedNow = 0;
    Phase phase = Phase::Follow;
    float reelAngle = 0.0f, spinFrom = 0.0f, spinTo = 0.0f, spinAge = 0.0f, spinTime = 1.0f, holdAge = 0.0f;
    int lit = -1, best = -1;
    bool litBest = false;

    // Land `fruit` on the pointer, always turning forward (bigger fruit come up), with extra turns
    // for big merges and chains. A merge mid-spin re-aims from where the reel is.
    void spin(int fruit, int combo) {
        float d = std::fmod(pointer - kSlotDeg * float(fruit) - reelAngle, 360.0f);
        if (d > 0.0f) d -= 360.0f;
        const int turns = (fruit >= 7 || combo >= 3) ? 2 : fruit >= 3 ? 1 : 0;
        if (turns == 0 && d < -180.0f) d += 360.0f;   // a small merge takes the short way
        spinFrom = reelAngle;
        spinTo = reelAngle + d - 360.0f * float(turns);
        spinAge = 0.0f;
        spinTime = kSpinBase + kSpinPerTurn * float(turns);
        phase = Phase::Spin;
        lit = fruit;
        litBest = fruit > best;
        best = std::max(best, fruit);
    }

    int turnReel(float dt, float heldAngle) {
        const float before = reelAngle;
        switch (phase) {
            case Phase::Spin: {
                spinAge += dt;
                const float x = std::min(1.0f, spinAge / spinTime), e = 1.0f - (1.0f - x) * (1.0f - x) * (1.0f - x);
                reelAngle = spinFrom + (spinTo - spinFrom) * e;
                if (x >= 1.0f) { phase = Phase::Hold; holdAge = 0.0f; }
                break;
            }
            case Phase::Hold:
                holdAge += dt;
                reelAngle = spinTo - 7.0f * std::sin(18.0f * holdAge) * std::exp(-9.0f * holdAge);   // the clunk as it stops
                if (holdAge >= kHoldSeconds) { phase = Phase::Follow; lit = -1; }
                break;
            case Phase::Follow: {
                float d = std::fmod(heldAngle - reelAngle, 360.0f);   // the short way back to the held fruit
                if (d > 180.0f) d -= 360.0f;
                if (d < -180.0f) d += 360.0f;
                reelAngle += d * (1.0f - std::exp(-dt * 11.0f));
                break;
            }
        }
        return std::abs(int(std::floor(reelAngle / kSlotDeg)) - int(std::floor(before / kSlotDeg)));
    }
};
