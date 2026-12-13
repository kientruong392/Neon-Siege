"""Original procedural scores and fleet voices. No downloads or extra dependencies."""
from array import array
from dataclasses import dataclass
from functools import lru_cache
import math
import random
import threading
import time
import pygame

TAU=math.tau


@dataclass(frozen=True)
class Score:
    """An eight-bar written melody, developed into a sixteen-bar A/B loop.

    Beats are quarter notes, except Iron Maw (7/8) and Brood Oracle (6/8),
    whose pulse is an eighth note. Each melody string occupies one bar;
    '-' is a rest. Neither melodies nor harmony are transposed templates.
    """
    title: str
    bpm: int
    meter: int
    lead: str
    bass: str
    chords: tuple
    melody: tuple
    kicks: tuple
    snares: tuple
    hats: tuple
    style: str


SCORES={
    "harbor": (Score("SAFE HARBOR",120,4,"","",(),(),(),(),(),"legacy"),),
    "salvage": (
        # Golden Salvage: high-stakes heist rush with gleaming bell-synth, countdown ticks and chimes.
        Score("GOLDEN SALVAGE - VAULT RUSH",148,4,"gold","pulse",
              ("A2 C3 E3","F2 A2 C3","G2 B2 D3","E2 G#2 B2"),
              ("A4:.5 C5:.5 E5:.75 G5:.25 E5:.5 D5:.5 C5:1", "F5:.5 C5:.5 A4:.75 C5:.25 D5:.5 E5:.5 C5:1",
               "G5:.5 D5:.5 B4:.75 D5:.25 E5:.5 F#5:.5 G5:1", "E5:.5 B4:.5 G#4:.5 B4:.5 E5:1 -:1",
               "A5:.5 E5:.5 C5:.5 E5:.5 G5:.5 F#5:.5 E5:1", "F5:.5 E5:.5 C5:.5 A4:.5 C5:.5 D5:.5 E5:1",
               "G5:.5 F#5:.5 D5:.5 B4:.5 D5:.5 E5:.5 G5:1", "G#5:.5 E5:.5 B4:.5 G#4:.5 A4:1.5 -:.5"),
              (0,1,2,3), (1,3), (0,.5,1,1.5,2,2.5,3,3.5), "salvage"),
    ),
    "battle": (
        # Ch 1 - Orbital Ruins: resolute D-minor warhorn march with taiko drums and driving ostinato.
        Score("ORBITAL RUINS - FLEET ASSAULT",132,4,"warhorn","drive",
              ("D2 A2 D3","Bb1 F2 Bb2","C2 G2 C3","A1 E2 A2"),
              ("D4:1.5 A3:.5 D4:.5 E4:.5 F4:1", "F4:1.5 E4:.5 D4:1 C4:1",
               "E4:1.5 D4:.5 C4:.5 D4:.5 E4:1", "C#4:2 E4:1 A4:1",
               "A4:1.5 G4:.5 F4:.5 G4:.5 A4:1", "Bb4:1.5 A4:.5 G4:1 F4:1",
               "G4:1.5 F4:.5 E4:.5 F4:.5 G4:1", "E4:1.5 C#4:.5 D4:2"),
              (0,1.5,2,3.5), (1,3), (0,.5,1,1.5,2,2.5,3,3.5), "orbital"),
        # Ch 2 - Asteroid Frontier: E-Phrygian heavy industrial siege riff with anvil impacts.
        Score("ASTEROID FRONTIER - IRON SIEGE",138,4,"guitar","drive",
              ("E2 B2 E3","F2 C3 F3","D2 A2 D3","E2 B2 E3"),
              ("E3:.75 E3:.25 G3:.5 F3:.5 E3:1 B3:1", "F3:.75 F3:.25 A3:.5 G3:.5 F3:1 E3:1",
               "D3:.5 F3:.5 A3:1 G3:.5 F3:.5 D3:1", "E3:1 B3:.5 A3:.5 G3:.5 F3:.5 E3:1",
               "B3:1.5 C4:.5 B3:.5 A3:.5 G3:1", "C4:1.5 B3:.5 A3:1 F3:1",
               "A3:1 G3:.5 F3:.5 G3:.5 A3:.5 B3:1", "F3:1.5 G3:.5 E3:2"),
              (0,.75,2,2.75), (1,3), (.5,1.5,2.5,3.5), "frontier"),
        # Ch 3 - Nebula Storm: sweeping tragic-epic 3/4 war waltz with dark strings, choir and war-toms.
        Score("NEBULA STORM - TEMPEST OF ASH",136,3,"strings","sub",
              ("C2 G2 C3 Eb3","Ab1 Eb2 Ab2 C3","F1 C2 F2 Ab2","G1 D2 G2 B2"),
              ("G4:1.5 Eb4:.5 C4:1", "Ab4:1.5 G4:.5 Eb4:1",
               "F4:1 Ab4:.5 C5:.5 Bb4:1", "B4:1.5 G4:.5 D4:1",
               "C5:1.5 Bb4:.5 G4:1", "Ab4:1 C5:.5 Eb5:.5 D5:1",
               "C5:1 Ab4:.5 F4:.5 Ab4:1", "G4:1.5 B4:.5 C5:1"),
              (0,1.5), (2,), (0,.5,1,1.5,2,2.5), "nebula"),
        # Ch 4 - Supernova: blazing F#-minor symphonic warfare with double-kick urgency.
        Score("SUPERNOVA - SOLAR CATACLYSM",148,4,"brass","drive",
              ("F#1 C#2 F#2","D2 A2 D3","B1 F#2 B2","C#2 G#2 C#3"),
              ("F#4:.5 F#4:.5 C#5:1 B4:.5 A4:.5 G#4:1", "A4:1.5 F#4:.5 D4:1 A4:1",
               "B4:.5 B4:.5 D5:1 C#5:.5 B4:.5 A4:1", "G#4:1.5 E#4:.5 C#4:1 G#4:1",
               "C#5:1.5 B4:.5 A4:.5 B4:.5 C#5:1", "D5:1.5 C#5:.5 A4:1 F#4:1",
               "B4:1 D5:.5 C#5:.5 B4:.5 A4:.5 G#4:1", "E#4:1 G#4:1 F#4:2"),
              (0,.5,2,2.5,3.5), (1,3), (0,.5,1,1.5,2,2.5,3,3.5), "supernova"),
        # Ch 5 - Event Horizon: monumental 5/4 cosmic dread with dark choir and colossal warhorns.
        Score("EVENT HORIZON - ABYSSAL STAND",134,5,"choir","sub",
              ("C#2 G#2 C#3","D2 A2 D3","A1 E2 A2","G#1 D#2 G#2"),
              ("C#4:2 G#4:1 A4:1 G#4:1", "D4:2 A4:1 G#4:1 F#4:1",
               "E4:1.5 F#4:.5 G#4:1 A4:2", "G#4:2 D#4:1 F#4:1 -:1",
               "C#5:2 B4:1 A4:1 G#4:1", "A4:2 F#4:1 D4:1 E4:1",
               "E4:1.5 G#4:.5 A4:1 B4:1 A4:1", "G#4:2 F#4:1 D#4:1 C#4:1"),
              (0,2,3.5), (1,3), (0,1,2,3,4), "horizon"),
    ),
    "boss": (
        # Ch 1 Boss: ferocious orchestral warhorn assault with military snares and dark choir.
        Score("SENTINEL - RED ALERT",152,4,"warhorn","drive",
              ("E2 B2 E3","C2 G2 C3","A1 E2 A2","B1 F#2 B2"),
              ("E4:.5 E4:.5 B4:1 G4:.5 F#4:.5 E4:1", "G4:1 C5:1 B4:1 G4:1",
               "A4:.75 G4:.25 E4:.5 C4:.5 A3:1 E4:1", "F#4:1 B4:1 D#4:1 B4:1",
               "E5:1.5 B4:.5 G4:.5 A4:.5 B4:1", "C5:1.5 B4:.5 G4:1 E4:1",
               "A4:1 C5:.5 B4:.5 A4:.5 G4:.5 F#4:1", "B4:1 F#4:.5 D#4:.5 E4:2"),
              (0,.5,2,2.5), (1,3,3.75), (0,.5,1,1.5,2,2.5,3,3.5), "sentinel"),
        # Ch 2 Boss: crushing 7/8 mechanical juggernaut stomp in D Phrygian.
        Score("TITAN CORE - CRUSH DEPTH",188,7,"growl","drive",
              ("D2 A2 D3","Eb2 Bb2 Eb3","C2 G2 C3","A1 E2 A2"),
              ("D4:1 D4:1 A4:1 F4:1 Eb4:1 D4:2", "Eb4:2 Bb4:1 G4:1 F4:1 Eb4:1 D4:1",
               "C4:1 G4:1 F4:1 Eb4:1 D4:1 C4:2", "A3:2 E4:1 G4:1 F4:1 E4:2",
               "D4:1 A4:1 Bb4:1 A4:1 F4:1 Eb4:1 D4:1", "Eb4:1 G4:1 Bb4:2 A4:1 G4:1 F4:1",
               "G4:1 F4:1 Eb4:1 D4:1 C4:1 D4:2", "E4:1 C#4:1 A3:2 C#4:1 D4:2"),
              (0,2,4,5.5), (1,3,6), (0,1,2,3,4,5,6), "colossus"),
        # Ch 3 Boss: galloping 6/8 symphonic boss requiem with soaring brass and choir.
        Score("SPECTRAL QUEEN - STORM REQUIEM",178,6,"brass","drive",
              ("A1 E2 A2","F1 C2 F2","D2 A2 D3","E1 B1 E2"),
              ("A4:1.5 E4:.5 A4:1 C5:1.5 B4:.5 A4:1", "F4:1.5 A4:.5 C5:1 A4:1 G4:1 F4:1",
               "D4:1 F4:1 A4:1 D5:1 C5:1 A4:1", "G#4:1.5 B4:.5 E5:1 B4:1 G#4:2",
               "E5:1.5 C5:.5 A4:1 E5:1 D5:1 C5:1", "C5:1.5 A4:.5 F4:1 C5:1 B4:1 A4:1",
               "D5:1.5 C5:.5 A4:1 F4:1 E4:1 D4:1", "E4:1 G#4:1 B4:1 E5:1 B4:1 A4:1"),
              (0,3,4.5), (2,5), (0,1,2,3,4,5), "seraph"),
        # Ch 4 Boss: relentless double-time electro-metal solar overdrive.
        Score("STELLAR TITAN - APOCALYPSE",164,4,"guitar","drive",
              ("F#1 C#2 F#2","D2 A2 D3","B1 F#2 B2","C#2 G#2 C#3"),
              ("F#3:.25 F#3:.25 C#4:.5 A3:.5 F#3:.5 G#3:.5 A3:.5 C#4:1", "D4:.5 A3:.5 F#3:.5 D3:.5 A3:1 F#3:1",
               "B3:.25 B3:.25 F#4:.5 D4:.5 B3:.5 A3:.5 F#3:.5 D4:1", "C#4:.5 G#3:.5 E#3:.5 G#3:.5 C#4:.5 D4:.5 E#4:1",
               "F#4:1 E#4:.5 C#4:.5 A3:.5 C#4:.5 F#4:1", "A4:.5 F#4:.5 D4:.5 A3:.5 F#3:1 A3:1",
               "F#4:.5 D4:.5 B3:.5 D4:.5 F#4:.5 A4:.5 B4:1", "G#4:.5 E#4:.5 C#4:.5 G#3:.5 F#4:1.5 -:.5"),
              (0,.5,1.5,2,2.5,3.5), (1,3), (0,.5,1,1.5,2,2.5,3,3.5), "helios"),
        # Ch 5 Boss: apocalyptic 5/4 choir, colossal sub-horns and silent time fractures.
        Score("VOID LEVIATHAN - END OF TIME",142,5,"choir","sub",
              ("C2 G2 C3","Db2 Ab2 Db3","Ab1 Eb2 Ab2","G1 D2 G2"),
              ("C4:1.5 Db4:.5 G4:1 F#4:1 Eb4:1", "Db4:1.5 Ab4:.5 G4:1 F4:1 -:1",
               "Ab4:1 G4:.5 Eb4:.5 C4:1 Eb4:1 G4:1", "G4:1.5 D4:.5 Db4:1 B3:1 -:1",
               "C5:1.5 G4:.5 Db5:1 C5:1 G4:1", "Ab4:1.5 G4:.5 F4:1 Eb4:1 Db4:1",
               "C5:1 Ab4:.5 F#4:.5 G4:1 Eb4:1 C4:1", "B4:1 F4:.5 Db4:.5 G4:1 -:1 C4:1"),
              (0,.5,2,2.5,4), (1.5,3.5), (0,1,2,3,4), "sovereign"),
    ),
}
VOICES={
    "falcon":("pulse",760,.11),"raptor":("needle",1280,.075),
    "bulwark":("dual",350,.18),"specter":("triad",620,.16),
    "vanguard":("hammer",155,.27),"tempest":("spark",1910,.065),
    "prism":("glass",1020,.23),"titan":("rail",285,.28),
    "lance":("artillery",90,.45),"hydra":("crystal",1390,.21),
    "nova":("bloom",565,.29),"reaper":("blade",390,.28),"aegis":("phase",215,.32),
}


def compose_legacy_menu(rate,channels,noise_state=None,pulse=None):
    """The original eight-second A-minor menu song, at its original sample rate.

    Copy the old effect RNG state instead of consuming it: restoring this song
    must not change the already-approved Titan missile or cannon samples.
    """
    rng=random.Random(2718)
    if noise_state is not None:rng.setstate(noise_state)
    roots=(110.0,87.307,130.813,97.999)
    intervals=(1.0,1.5,2.0,2.3784,2.0,1.5,2.9966,2.0)
    samples=array("h")
    for index in range(rate*8):
        if pulse and index%4096==0:pulse()
        t=index/rate;root=roots[min(3,int(t//2))]
        step=int(t/.25)%8;note_t=t%.25
        arp=root*4*intervals[step]
        note_env=min(1,note_t/.015)*max(0,1-note_t/.25)**2
        bass_env=min(1,(t%2)/.025)*min(1,(2-t%2)/.03)
        value=.16*math.sin(TAU*root*t)*bass_env
        value+=.15*math.sin(TAU*arp*t)*note_env
        beat_t=t%.5
        value+=.23*math.sin(TAU*(48*beat_t+5*(1-math.exp(-30*beat_t))))*math.exp(-24*beat_t)
        value+=rng.uniform(-1,1)*.045*math.exp(-80*note_t)
        samples.extend([int(value*24000)]*channels)
    return samples.tobytes()


def _midi(note):
    key={"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}[note[0]]
    accidental=(1 if "#" in note else -1 if "b" in note else 0)
    return (int(note[-1])+1)*12+key+accidental


def _phrase(line):
    cursor=0.0
    for token in line.split():
        name,length=token.split(":");length=float(length)
        yield cursor,length,None if name=="-" else _midi(name)
        cursor+=length


@lru_cache(maxsize=32)
def _instrument(name):
    """Band-limited additive patches with pre-baked analog warmth and ensemble grit."""
    specs={
        "warhorn":((1,.82,.68,.52,.38,.28,.20,.14,.09,.05), 1.45),
        "brass":((1,.75,.62,.48,.35,.24,.16,.10,.06), 1.25),
        "strings":((1,.60,.44,.32,.24,.18,.13,.09,.06,.04), 1.0),
        "guitar":((1,.42,.72,.30,.52,.22,.34,.14,.20,.10), 2.1),
        "growl":((1,.72,.56,.44,.34,.26,.18,.12,.08), 1.9),
        "choir":((.85,.30,.62,.45,.18,.32,.12,.08), 1.0),
        "drive":((1,.58,.38,.24,.14,.08), 1.35),
        "sub":((1,.24,.06), 1.0),
        "pad":((1,.32,.26,.14,.08), 1.0),
        "gold":((1,.18,.48,.10,.26,.08,.16), 1.0),
        "pulse":((1,.50,.35,.18,.10), 1.2),
        "beacon":((1,.22,.09), 1.0), "pluck":((1,.25,.16,.06), 1.0),
        "flute":((1,.05,.13), 1.0), "glass":((1,.03,.32,.02,.12), 1.0),
        "mallet":((1,.03,.42,.02,.11), 1.0), "round":((1,.08), 1.0),
        "rubber":((1,.27,.09), 1.0),
    }
    harmonics,saturation=specs[name]
    scale=sum(harmonics)
    raw=[sum(gain*math.sin(TAU*i*(h+1)/2048) for h,gain in enumerate(harmonics))/scale for i in range(2048)]
    if saturation>1.0:
        norm=math.tanh(saturation)
        raw=[math.tanh(v*saturation)/norm for v in raw]
    return tuple(raw)


def compose_score(rate,channels,theme,variant,cancel=None):
    """Render explicitly written notes, counterlines, bass and themed percussion.

    Native-rate PCM avoids duplicated half-rate samples. Combat scores use dark
    orchestral-synth brass, strings, choir, heavy riffs and war drums; Golden
    Salvage uses a distinct gleaming vault-rush arrangement.
    """
    if theme=="harbor":return compose_legacy_menu(rate,channels)
    score=SCORES[theme][variant];beat=60/score.bpm
    duration=16*score.meter*beat;count=round(duration*rate)
    mix=array("f",[0])*count
    background=threading.current_thread() is not threading.main_thread()

    def checkpoint():
        if cancel is not None and cancel.is_set():return False
        if background:time.sleep(.001)
        return True

    def note(at,length,midi,patch,gain):
        start=round(at*beat*rate);n=max(2,round(length*beat*rate))
        if start>=count:return
        table=_instrument(patch);hz=440*2**((midi-69)/12)
        step=hz*2048/rate;phase=0.0
        attack=.055 if patch in ("pad","choir","strings") else .024 if patch=="warhorn" else .006
        release=min(.14 if patch in ("pad","choir","strings","warhorn") else .04,n/rate*.32)
        inv_attack=1/(attack*rate);inv_release=1/max(1.0,release*rate)
        percussive=patch in ("pluck","mallet","glass","rubber","gold")
        ensemble=patch in ("warhorn","brass","strings","choir","pad","guitar","growl")
        detune=1.0042 if patch in ("choir","strings","pad") else 1.0032
        sustain_drop=.28 if patch not in ("pad","choir","sub","strings","warhorn") else 0.0
        gold_patch=patch=="gold"
        bell_patch=patch in ("glass","mallet")
        limit=min(n,count-start);inv_n=1/n;inv_rate=1/rate
        for i in range(limit):
            if i&8191==0 and not checkpoint():return
            env=min(1.0,i*inv_attack,(n-i)*inv_release)
            if percussive:env*=math.exp(-i*inv_n*(3.2 if gold_patch else 4.2))
            elif sustain_drop:env*=1.0-i*inv_n*sustain_drop
            phase+=step
            value=table[int(phase)&2047]
            if ensemble:value=.70*value+.30*table[int(phase*detune)&2047]
            elif gold_patch:
                t=i*inv_rate
                value=.76*value+.24*math.sin(TAU*hz*3.005*t)*math.exp(-t*11)
            elif bell_patch:
                t=i*inv_rate
                value=.83*value+.17*math.sin(TAU*hz*2.71*t)*math.exp(-t*9)
            mix[start+i]+=value*gain*env

    @lru_cache(maxsize=32)
    def drum(kind):
        rng=random.Random(7300+sum(map(ord,kind)))
        length={"kick":.32,"taiko":.42,"snare":.19,"hat":.055,"metal":.25,
                "tom":.28,"clock":.04,"crash":.62,"chime":.20}[kind]
        out=array("f");low=0.0
        for i in range(round(length*rate)):
            t=i/rate;n=rng.uniform(-1,1);low+=.18*(n-low)
            if kind=="kick":
                v=(math.sin(TAU*(38*t+4.4*(1-math.exp(-t*42))))*math.exp(-t*13)
                   +.24*low*math.exp(-t*90))
            elif kind=="taiko":
                v=(math.sin(TAU*(46*t+4.8*(1-math.exp(-t*22))))*math.exp(-t*6.8)
                   +.32*low*math.exp(-t*38))
            elif kind=="snare":
                v=(.72*(n-low*.45)+.34*math.sin(TAU*195*t)*math.exp(-t*35))*math.exp(-t*21)
            elif kind=="hat":
                v=(n-low)*.34*math.exp(-t*110)
            elif kind=="metal":
                v=((math.sin(TAU*293*t)+.5*math.sin(TAU*619*t)+.3*math.sin(TAU*947*t))*.42*math.exp(-t*16)
                   +.35*math.sin(TAU*90*t)*math.exp(-t*32))
            elif kind=="tom":
                v=math.sin(TAU*(52*t+3.2*(1-math.exp(-t*24))))*math.exp(-t*11)
            elif kind=="crash":
                v=((n-low)*.55+.16*math.sin(TAU*1480*t)+.12*math.sin(TAU*2310*t))*math.exp(-t*5.4)
            elif kind=="chime":
                v=(.52*math.sin(TAU*1568*t)+.32*math.sin(TAU*2349*t)+.18*math.sin(TAU*3136*t))*math.exp(-t*16)
            else:
                v=(math.sin(TAU*1680*t)+.35*math.sin(TAU*3360*t))*math.exp(-t*140)*.34
            out.append(v*min(1,t/.002))
        return out

    def hit(at,kind,gain):
        start=round(at*beat*rate)
        for i,value in enumerate(drum(kind)):
            if start+i>=count:break
            mix[start+i]+=value*gain

    boss=theme=="boss"
    salvage=theme=="salvage"
    for bar in range(16):
        if not checkpoint():return None
        at=bar*score.meter;phrase=tuple(_phrase(score.melody[bar%8]))
        if abs(sum(length for _,length,_ in phrase)-score.meter)>.001:
            raise ValueError(f"{score.title}: bar {bar%8+1} has the wrong duration")
        chord=tuple(map(_midi,score.chords[bar%len(score.chords)].split()))
        root=chord[0]
        fracture=score.style=="sovereign" and bar%8 in (3,7)

        if salvage:
            # Distinct Golden Salvage heist-rush arrangement: gleaming bell lead,
            # syncopated vault synth bass, countdown ticks and sparkling chimes.
            if bar in (0,8):hit(at,"crash",.19)
            for offset,length,midi in phrase:
                if midi is None:continue
                note(at+offset,length*.86,midi,"gold",.30)
                if bar>=8:
                    note(at+offset,length*.72,midi-12,"pulse",.10)
            for idx,midi in enumerate(chord):
                note(at+idx*.5,.42,midi+12,"gold",.095 if bar<8 else .12)
                if bar>=8:
                    note(at+2+idx*.5,.38,midi+12,"gold",.11)
            bass_steps=((0,0),(.5,0),(1.5,7),(2,0),(2.5,0),(3,5),(3.5,7))
            for step,semi in bass_steps:
                note(at+step,.38,root-12+semi,"pulse",.25)
            for step in score.kicks:hit(at+step,"kick",.36)
            for step in score.snares:hit(at+step,"snare",.17)
            for step in score.hats:hit(at+step,"clock" if step%1==0 else "hat",.10)
            hit(at,"chime",.16)
            hit(at+2.5,"chime",.14 if bar>=8 else .10)
            if bar%4==3:
                for step in (.0,.25,.5,.75):hit(at+3+step,"snare",.11+step*.12)
            continue

        # Epic combat & boss arrangement: massive cinematic impacts, war drums,
        # dark choir/brass swells and driving low-register ostinato.
        if bar in (0,8) and not fracture:
            hit(at,"crash",.24 if boss else .20)
        if not fracture:
            hit(at,"taiko",.46 if boss else .38)
            if bar>=8 and score.meter>=4:
                hit(at+2,"taiko",.34 if boss else .26)

        for offset,length,midi in phrase:
            if midi is None:continue
            note(at+offset,length*(.92 if boss else .94),midi,score.lead,.32 if boss else .28)
            if bar>=8:
                layer="choir" if score.lead in ("warhorn","brass","strings") else "warhorn"
                shift=12 if score.style in ("frontier","helios") else -12 if midi>=64 else 0
                note(at+offset,length*.88,midi+shift,layer,.13 if boss else .10)

        pad_patch="choir" if (boss or bar>=8 or score.style in ("nebula","horizon","sovereign")) else "pad"
        pad_gain=.095 if (boss or bar>=8) else .075
        for midi in chord:
            note(at,score.meter*.98,midi+12,pad_patch,pad_gain)

        # Deep sub anchor on beat 0 for cinematic weight.
        note(at,score.meter*.88,root,"sub",.24 if boss else .20)

        if score.style in ("nebula","horizon","sovereign"):
            ost_steps=range(score.meter*2)
            for step in ost_steps:
                if fracture and step>=2:continue
                accent=7 if step%score.meter==score.meter-1 else (1 if score.style=="sovereign" and step==3 else 0)
                note(at+step*.5,.36,root+12+accent,"strings",.14 if bar>=8 else .11)
        else:
            phrygian=score.style in ("frontier","colossus")
            for step in range(score.meter*2):
                if (step+bar)%8==7:continue
                semi=1 if (phrygian and step==score.meter*2-1) else (7 if step%4==3 else 0)
                note(at+step*.5,.40,root+semi,score.bass,.25 if boss else .22)

        for step in score.kicks:
            if not fracture or step<1:hit(at+step,"kick",.44 if boss else .38)
        for step in score.snares:
            if fracture:continue
            kind=("metal" if score.style in ("frontier","colossus") else
                  "tom" if score.style in ("nebula","seraph","horizon") else "snare")
            hit(at+step,kind,.25 if boss else .19)
        for step in score.hats:
            if not fracture:
                hit(at+step,"clock" if score.style in ("horizon","sovereign") else "hat",.10 if boss else .07)
        if not fracture and ((boss and bar%2==1) or (not boss and bar%4==3)):
            fill_kind="tom" if score.style in ("nebula","seraph","horizon","colossus") else "snare"
            for step in (.0,.25,.5,.75):
                hit(at+score.meter-1+step,fill_kind,.14+step*.14)

    # Peak normalization (never hard clip); one gain across the whole piece.
    peak=max(abs(x) for x in mix) or 1
    gain=24000/peak;samples=array("h")
    for i,value in enumerate(mix):
        if i&8191==0 and not checkpoint():return None
        fade=min(1,i/(rate*.012),(count-1-i)/(rate*.018))
        samples.extend([round(value*gain*fade)]*channels)
    return samples.tobytes()


# Warm descending laser chirps in the spirit of the original shot sound.
# No clipped oscillators, metallic FM or white-noise spike on rapid-fire guns.
LASER_PROFILES={
    "falcon":(1100,210,.11,.14), "raptor":(1000,320,.09,.10),
    "bulwark":(680,160,.16,.18), "specter":(880,220,.16,.13),
    "tempest":(920,300,.075,.08), "hydra":(1160,390,.19,.12),
    "nova":(760,230,.23,.16),
}


def laser_samples(rate,channels,ship,variation):
    start,end,duration,harmonic=LASER_PROFILES[ship]
    tuning=1+(variation-1)*.025;phase=0.0;low=low2=0.0
    alpha=1-math.exp(-TAU*1900/rate);samples=array("h")
    for index in range(round(duration*rate)):
        t=index/rate;f=t/duration
        hz=(end+(start-end)*math.exp(-3.4*f))*tuning
        phase+=TAU*hz/rate
        tone=math.sin(phase)+harmonic*math.sin(phase*2)
        if ship=="bulwark":tone=.82*tone+.18*math.sin(phase*.994)
        elif ship=="specter":tone*=.9+.1*math.cos(TAU*12*t)
        elif ship=="hydra":tone+=.045*math.sin(phase*3)*math.exp(-t*22)
        elif ship=="nova":tone*=.86+.14*math.cos(TAU*8*t)
        low+=alpha*(tone-low);low2+=alpha*(low-low2)
        env=min(1,t/.005,(duration-t)/.012)*(1-f)**1.45
        samples.extend([round(low2*21500*env)]*channels)
    return samples


def weapon_samples(rate,channels,ship,variation=0,role="fire"):
    if role=="fire" and ship in LASER_PROFILES:
        return laser_samples(rate,channels,ship,variation)
    voice,pitch,duration=VOICES[ship]
    pitch*=1+(variation-1)*.025
    if role=="boost":duration=.30;pitch*=.22
    if role=="charge":duration=.50;pitch=max(100,pitch*.45)
    rng=random.Random(5301+list(VOICES).index(ship)*97+variation)
    samples=array("h");phase=0
    for index in range(round(rate*duration)):
        t=index/rate;f=t/duration
        freq=pitch*(1.7-1.3*f) if voice not in ("crystal","glass","phase") else pitch*(.75+.5*f)
        phase+=TAU*freq/rate
        n=rng.uniform(-1,1)
        if voice=="pulse":v=.8*math.sin(phase)+.2*math.sin(phase*2)
        elif voice=="needle":v=.7*math.tanh(2*math.sin(phase))+.3*math.sin(phase*3)
        elif voice=="dual":v=.6*math.sin(phase)+.4*math.sin(phase*.748)
        elif voice=="triad":v=(math.sin(phase)+math.sin(phase*1.2599)+math.sin(phase*1.5))/3
        elif voice=="spark":v=.6*math.sin(phase+2*math.sin(phase*.31))+.4*n*math.exp(-t*45)
        elif voice=="glass":v=.7*math.sin(phase+1.8*math.sin(phase*.51))+.3*math.sin(phase*2.01)
        elif voice=="rail":v=.65*math.sin(phase)+.18*math.sin(phase*4.1)+.5*n*math.exp(-t*42)
        elif voice=="artillery":v=.6*math.sin(phase)+.7*n*math.exp(-t*15)
        elif voice=="crystal":v=.6*math.sin(phase)+.25*math.sin(phase*2.71)+.15*math.sin(phase*4.13)
        elif voice=="bloom":v=(math.sin(phase)+.6*math.sin(phase*1.5)+.4*math.sin(phase*2.5))*.5
        elif voice=="hammer":v=.75*math.sin(phase)+.5*n*math.exp(-t*35)
        elif voice=="blade":v=.45*n*math.sin(math.pi*f)+.55*math.sin(phase+3*math.sin(phase*2.4))
        else:v=math.sin(phase+2*math.sin(phase*.5))*.8+.2*math.sin(phase*2)
        if role=="boost":v=.5*v+.5*n*(1-f)
        if role=="charge":
            env=(.38+.12*math.sin(TAU*8*t))*min(1,t/.008,(duration-t)/.008)
        else:env=min(1,t/.003)*(1-f)**1.7
        # Smooth loop seam for charge hum, and de-click other transients.
        fade=1 if role=="charge" else min(1,(duration-t)/.008)
        samples.extend([round(max(-1,min(1,v))*23000*env*fade)]*channels)
    return samples


class FleetAudio:
    """Player-only voices and one fixed composition per chapter/boss encounter."""
    def init_fleet_audio(self,progress=None,pulse=None):
        # This is precisely where the original menu was generated, before any
        # fleet-only effects. Copy, never advance, that legacy noise stream.
        legacy_noise_state=self.noise.getstate()
        completed=0;total=len(VOICES)*4+6
        def ready(status):
            nonlocal completed
            completed+=1
            if progress:progress(completed/total,status)
        self.weapon_sounds={}
        for key in VOICES:
            self.weapon_sounds[key]=[]
            for variation in range(3):
                self.weapon_sounds[key].append(self.sound(weapon_samples(self.rate,self.channels,key,variation)))
                ready("Fleet weapons: "+key.upper())
        self.boost_sounds={}
        for key in VOICES:
            self.boost_sounds[key]=self.sound(weapon_samples(self.rate,self.channels,key,1,"boost"))
            ready("Fleet engines: "+key.upper())
        self.charge_sounds={}
        for key in ("lance","aegis"):
            self.charge_sounds[key]=self.sound(weapon_samples(self.rate,self.channels,key,1,"charge"))
            ready("Charge audio: "+key.upper())
        self.role_sounds={}
        for key,args in (("dash",(.34,260,1480,.10)),("thrust",(.14,870,180,.18))):
            self.role_sounds[key]=self.make_effect(*args)
            ready("Fleet abilities: "+key.upper())
        self.weapon_channels=(pygame.mixer.Channel(4),pygame.mixer.Channel(5))
        self.boost_channel=pygame.mixer.Channel(6);self.charge_channel=pygame.mixer.Channel(7)
        pygame.mixer.set_reserved(9)
        self.siren_channel=pygame.mixer.Channel(8)
        self.siren_active=False
        siren=array("h");phase=0.0
        for index in range(self.rate*2):
            if pulse and index%4096==0:pulse()
            t=index/self.rate
            hz=630+260*(.5+.5*math.sin(TAU*t))
            phase+=TAU*hz/self.rate
            fade=min(1,t/.012,(2-t)/.012)
            value=round(15000*(math.sin(phase)+.12*math.sin(phase*2))*(.8+.2*math.sin(TAU*4*t))*fade)
            siren.extend([value]*self.channels)
        self.siren_sound=self.sound(siren)
        ready("Station security audio ready")
        self.weapon_index=0;self.charge_ship=None;self.charge_fraction=0
        first=pygame.mixer.Sound(buffer=compose_legacy_menu(self.rate,self.channels,legacy_noise_state,pulse=pulse))
        ready("Harbor soundtrack ready")
        self.scores={("harbor",0):first};self.music=first;self.boss_music=first
        self.track="harbor";self.score_index=0;self.score_chapter=0;self.score_pending=False
        self.track_title=SCORES["harbor"][0].title
        from game.audio.audio_cache import ScoreCache
        self.score_errors={}
        self.score_cache=ScoreCache(self.rate,self.channels,self.score_errors)
        # Prepare the first battle and golden salvage themes while on the menu.
        self.score_cache.request(("salvage",0))
        self.score_cache.request(("battle",0))

    def fleet_levels(self):
        volume=self.volume*self.game_volume
        for key,sounds in self.weapon_sounds.items():
            for sound in sounds:sound.set_volume(volume*(.23 if key=="tempest" else .36))
        for sound in self.boost_sounds.values():sound.set_volume(volume*.33)
        for sound in self.role_sounds.values():sound.set_volume(volume*.37)
        if hasattr(self,"missile_launch_sound"):self.missile_launch_sound.set_volume(volume*.40)
        self.siren_sound.set_volume(volume*.28)
        self.charge_channel.set_volume(volume*(.05+.12*self.charge_fraction))

    def weapon(self,ship,role="fire"):
        if not self.available or ship not in self.weapon_sounds:return
        if role=="boost":self.boost_channel.play(self.boost_sounds[ship]);return
        now=pygame.time.get_ticks();token="weapon:"+ship+":"+role
        if now-self.last_played.get(token,-1000)<22:return
        self.last_played[token]=now
        if role=="missile":
            self.cannon_channel.play(self.missile_launch_sound)
            return
        if ship=="lance":self.cannon_channel.play(self.effects["cannon"])
        index=self.weapon_index;self.weapon_index+=1
        sound=self.weapon_sounds[ship][index%3]
        if ship=="aegis" and role in self.role_sounds:sound=self.role_sounds[role]
        self.weapon_channels[index%2].play(sound)

    def charge(self,ship,fraction,active):
        if not self.available:return
        if not active or ship not in self.charge_sounds:
            if self.charge_ship is not None:self.charge_channel.fadeout(70)
            self.charge_ship=None;return
        if self.charge_ship!=ship:
            self.charge_channel.play(self.charge_sounds[ship],loops=-1,fade_ms=70)
            self.charge_ship=ship
        self.charge_fraction=max(0,min(1,fraction))
        self.charge_channel.set_volume(self.volume*self.game_volume*(.05+.12*self.charge_fraction))

    def set_track(self,track,chapter=None):
        if not self.available:return
        if track not in SCORES:track="battle"
        chapter=self.score_chapter if chapter is None else chapter
        index=0 if len(SCORES[track])==1 else max(0,min(len(SCORES[track])-1,int(chapter)))
        same_song=self.track==track and self.score_index==index
        self.track=track;self.score_chapter=chapter
        if same_song:return
        self.score_index=index;self.score_pending=True
        if (track,index) not in self.scores:
            self.score_cache.request((track,index))
        self.update(False)

    def update(self,start_worker=True):
        if not self.available:return
        try:
            result=self.score_cache.poll() if start_worker else None
            if result is not None:
                key,pcm=result
                self.scores[key]=pygame.mixer.Sound(buffer=pcm)
                if key==("boss",0):self.boss_music=self.scores[key]
            key=(self.track,self.score_index)
            if self.score_pending:
                if key not in self.scores:return
                self.music_channel.play(self.scores[key],loops=-1,fade_ms=300)
                self.track_title=SCORES[self.track][self.score_index].title
                self.score_pending=False
            # Loop THIS chapter's A/B arrangement. Never rotate into another
            # chapter's theme just because a music loop reached its end.
            if not self.music_channel.get_busy() and key in self.scores:
                self.music_channel.play(self.scores[key],loops=-1)
        except pygame.error:
            self.available=False

    def close(self):
        self.set_siren(False)
        if hasattr(self,"score_cache"):self.score_cache.close()

    def set_siren(self,active):
        if not self.available or not hasattr(self,"siren_channel"):return
        if active and not self.siren_active:
            self.siren_channel.play(self.siren_sound,loops=-1,fade_ms=180)
        elif not active and self.siren_active:self.siren_channel.fadeout(250)
        self.siren_active=bool(active)
