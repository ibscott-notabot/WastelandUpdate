"""Build Inca + The Courier 1.2.1 from local Steam files. Python 3.12.
Unofficial work for EU4 1.37.5. See README.md for credits and limits.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,hashlib,json,re
from collections import defaultdict
from textwrap import indent,dedent
if __name__ != '__main__':
    raise ImportError("Run this as a standalone command")
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('game',type=Path,help='EU4 installation directory')
parser.add_argument('--workshop',type=Path,help='Steam workshop/content/236850 directory')
parser.add_argument('--output',type=Path,default=Path('Courier-1.2.1'),help='New folder outside Steam and the launcher')
args=parser.parse_args()
g=GAME=args.game.resolve()
if not (GAME/'launcher-settings.json').is_file():parser.error('Select the folder with eu4.exe and launcher-settings.json')
workshop=(args.workshop or GAME.parents[1]/'workshop/content/236850').resolve()
SOURCE=workshop/'2973202821'
legacy=workshop/'2068586727'
WORK=args.output.resolve()
if WORK.exists() or WORK.is_relative_to(GAME) or WORK.is_relative_to(workshop):
    parser.error("Provide a new output folder outside EU4 and the Workshop")
for folder in [SOURCE,legacy]:
    if not (folder/'history/provinces').is_dir():parser.error(f'Missing original mod in {folder}')
ID='WWCourier'
NAME='Fallout: Wild Wasteland - Inca + The Courier'
STAGE=base=WORK/'mod'/ID
def require(cond,message):
    if not cond: raise ValueError(message)
def sha(data):return hashlib.sha256(data).hexdigest()
def emit(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data if isinstance(data,bytes) else data.encode('ascii'))
def load(path):return path.read_bytes().decode('latin1')
def lua(path):
    result={}
    group=None
    for line in load(path).splitlines():
        code=line.split('--')[0].strip()
        if not code or code in ('},','}'):continue
        if code.endswith('{'):
            group=code.split('=')[0].strip()
            continue
        m=re.fullmatch(r'(\w+)\s*=\s*("[\w.]+"|-?[\d.]+)[;,]?',code)
        require(m and group,code)
        result[group+'.'+m[1]]=m[2]
    return result
def overrides(path):
    return dict(re.findall(r'^NDefines\.(\w+\.\w+)\s*=\s*(\S+)',load(path),re.M))
def check_inputs():
    require(json.loads((GAME/'launcher-settings.json').read_text())['rawVersion']=='v1.37.5.0','Run from the 1.37.5.0 EU4 directory')
    require('remote_file_id="2973202821"' in load(SOURCE/'descriptor.mod') and 'supported_version="1.36.0"' in load(SOURCE/'descriptor.mod'),'Check Workshop source version')
def build():
    check_inputs()
    require(not STAGE.exists(),'Candidate already exists. Archive it before rebuilding.')
    STAGE.mkdir(parents=True)
    # Use the local Workshop payload. Omit authoring files, caches, old metadata,
    # the empty checksum manifest, and settings now supplied by the game.
    omit={'.psd','.obj','.mtl','.blend','.blend1','.ini','.db','.py'}
    skip={'common/defines.lua','dlc_metadata/dlc_info/00_dlc_info.txt'}
    for f in (SOURCE/'common/defines').glob('*.lua'):
        defaults=overrides(GAME/f.relative_to(SOURCE))
        require(overrides(f).items()<=defaults.items(),f'New difficulty customization in {f}')
    paths=[f for f in SOURCE.rglob('*') if f.is_file() and f.parent!=SOURCE
           and f.suffix.lower() not in omit and f.relative_to(SOURCE).as_posix() not in skip
           and f.parent!=SOURCE/'common/defines']
    def transfer(f):
        key=f.relative_to(SOURCE).as_posix()
        data=f.read_bytes()
        emit(STAGE/key,data)
        return key,sha(data)
    with ThreadPoolExecutor(8) as pool:
        source_hashes=dict(pool.map(transfer,paths))
    require(len(source_hashes)==len(paths),'Duplicate files')
    print(len(paths),'local source files staged',flush=True)
    compatibility()
def compatibility():
    vanilla=lua(GAME/'common/defines.lua')
    old=lua(SOURCE/'common/defines.lua')
    require(old.keys()<=vanilla.keys(),'Unexpected old keys')
    diff={k:v for k,v in old.items() if v!=vanilla[k]}
    content=['-- Fallout campaign overrides for Inca. Other values come from EU4.']
    content.extend(f'NDefines.{k} = {v}' for k,v in diff.items())
    emit(STAGE/'common/defines/zz_wild_wasteland.lua','\r\n'.join(content)+'\r\n')
    print(len(diff),'overrides. Inheriting',sorted(vanilla.keys()-old.keys()))
    paths=re.findall(r'^replace_path="([^"]+)"',load(SOURCE/'descriptor.mod'),re.M)
    paths=set(paths)-{'common/centres_of_trade','common/native_advancement'}
    paths.update('common/'+k for k in ('ancestor_personalities','centers_of_trade','federation_advancements','government_mechanics','subject_type_upgrades'))
    require(all((GAME/p).is_dir() for p in paths),'Unknown replacement directory')
    descriptor=[f'name="{NAME}"','version="1.2.1-local"','supported_version="1.37.*"','tags={ "Alternative History" }']
    descriptor.extend(f'replace_path="{p}"' for p in sorted(paths))
    emit(STAGE/'descriptor.mod','\r\n'.join(descriptor)+'\r\n')

    # Only a fixed-map campaign is provided. The old placeholder 2056 is outside the map.
    p=STAGE/'map/default.map'
    data,n=re.subn(rb'only_used_for_random\s*=\s*\{\s*2056\s*#[^}]*\}',b'only_used_for_random = { }',(SOURCE/'map/default.map').read_bytes())
    require(n==1,'Review the random-world placeholder')
    emit(p,data)
    p=STAGE/'map/area.txt'
    data=(SOURCE/'map/area.txt').read_bytes()
    for i in (1504,1739,1893,1778,1847):
        hits=list(re.finditer(rb'\b'+str(i).encode()+rb'\b',data))
        require(len(hits)==2 and b'}' not in data[hits[0].end():hits[1].start()],'Review duplicate sea area')
        data=data[:hits[1].start()]+data[hits[1].end():]
    emit(p,data)
    # No vanilla mission effects in the Fallout world.
    emit(STAGE/'common/on_actions/zz_ww_inca.txt','# Removed infrastructure has no Fallout-specific effect.\r\non_expanded_infrastructure_removed = { }\r\n')
    extras()

def extras():
    p=Path('common/countries/X02 - Shi Empire.txt')
    data=(SOURCE/p).read_bytes()
    require(data.count(b'chinesegfx')==1,'Review Shi graphical culture')
    emit(STAGE/p,data.replace(b'chinesegfx',b'shi_gfx'))
    # Keep the mod's wording while permitting new interface keys in the underlying files.
    for stem in ('tmm','messages','goose_1_35','triggers_and_effects','rule_britannia'):
        rel=Path('localisation')/(stem+'_l_english.yml')
        target=STAGE/'localisation/replace'/('ww_'+rel.name)
        if (STAGE/rel).exists():
            require((STAGE/rel).read_bytes()==(SOURCE/rel).read_bytes() and not target.exists(),'Review replacement source')
            target.parent.mkdir(parents=True,exist_ok=True)
            (STAGE/rel).rename(target)
        require(target.read_bytes()==(SOURCE/rel).read_bytes(),'Missing original localisation')
    labels=['l_english:', ' LPN:0 "Lo Pan"', ' LPN_ADJ:0 "Lo Pan"', ' NWD:0 "Nuka-World"', ' NWD_ADJ:0 "Nuka-World"']
    emit(STAGE/'localisation/replace/ww_names_l_english.yml',('\r\n'.join(labels)+'\r\n').encode('utf-8-sig'))
    # These two dormant country tags had no flag art. Construct original heraldic
    # patterns from the colours in the country definitions for the flag atlas.
    import struct
    for tag in ('CPY','LPN'):
        rel=Path('gfx/flags')/(tag+'.tga')
        require(not (SOURCE/rel).exists(),'Recheck missing flag list')
        header=struct.pack('<BBB5xHHHHBB',0,0,2,0,0,128,128,24,32)
        pixels=bytearray()
        cream=(245,216,146)
        black=(31,28,26)
        for y in range(128):
            for x in range(128):
                u,v=abs(x-63.5),abs(y-63.5)
                if tag=='LPN':
                    c=(40,130,125)
                    if 44<=u+v<=50 or u+v>=100: c=cream
                    if u+v<=35:c=black
                    if max(u,v)<=16 and min(u,v)>=5:c=cream
                else:
                    c=(200,80,60)
                    if u+v>=84:c=black
                    if 57<=u+v<64:c=cream
                    if u<=26 and y>=40 and y<=93 and (y>=61 or u*u+(y-61)**2<=26**2):c=black
                    if (u<=4 and 53<=y<=86) or (u<=15 and 62<=y<=69):c=cream
                pixels.extend(c[::-1])
        emit(STAGE/rel,header+pixels)


build()
def read(p):return p.read_bytes().decode('latin1')
def txt(p):return re.sub(r'"[^"\r\n]*"|#.*',lambda m:m[0] if m[0].startswith('"') else '',p.read_bytes().decode('latin1').replace('\r',''))
def get(t,k,default='-'):
 m=re.search(r'(?m)^\s*'+k+r'\s*=\s*"?([\w.-]+)',t)
 return m[1] if m else default
def provinces(b):return {int(re.match(r'\d+',p.name)[0]):txt(p) for p in (b/'history/provinces').glob('*.txt')}
def nations(b):return {p.name[:3]:txt(p) for p in (b/'history/countries').glob('*.txt')}

def diplomacy(b):
 return [(get(a,'first'),get(a,'second'),get(a,'subject_type'),get(a,'start_date'),get(a,'end_date')) for p in (b/'history/diplomacy').glob('*.txt') for a in re.findall(r'dependency\s*=\s*\{([^}]+)\}',txt(p))]

def parts(t):
    depth=0
    start=0
    for m in re.finditer(r'"[^"\n]*"|[{}]|\n',t):
        if m[0]=='{':depth+=1
        elif m[0]=='}':depth-=1
        if depth==0 and m[0]=='\n':
            a=t[start:m.start()].strip()
            if a:yield a
            start=m.end()
    if t[start:].strip():yield t[start:].strip()
def entries(t):return [(m[1],m[2].strip()) for x in parts(t) if (m:=re.fullmatch(r'(\S+?)\s*=\s*(.+)',x,re.S))]
def effective(t,year):
    normal=[];dated=[]
    for k,v in entries(t):
        if re.fullmatch(r'\d+\.\d+\.\d+',k):
            dt=tuple(map(int,k.split('.')))
            if dt<=(year,1,1):dated.append((dt,v))
        else:normal.append((k,v))
    for _,v in sorted(dated,key=lambda x:x[0]):normal.extend(entries(v[1:-1]))
    return normal

def check(test,msg):
    if not test:raise ValueError(msg)
def digest(data):return hashlib.sha256(data).hexdigest()
def write(p,body):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(body if isinstance(body,bytes) else (body.strip('\n').replace('\r','')+'\n').replace('\n','\r\n').encode('latin1'))
def raw(p):return read(p).replace('\r','')

def snapshot(path,year):
    p=provinces(path)
    return dict(pe={i:dict(effective(t,year)) for i,t in p.items()},p=p,
        ce={i:dict(effective(t,year)) for i,t in nations(path).items()},dip=diplomacy(path))
A,B=snapshot(legacy,2282),snapshot(base,2290)
def paths(b,sub):
    return {int(re.match(r'\d+',p.name)[0]) if sub=='provinces' else p.name[:3]:p.relative_to(b) for p in (b/'history'/sub).glob('*.txt')}
P=paths(base,'provinces')
C=paths(base,'countries')
def block(k,t):return k+' = {\n'+indent(t.strip(),'    ')+'\n}\n'
def rows(kvs):return '\n'.join(f'{k} = {v}' for k,v in kvs)
def cores(H,i):return {v for k,v in effective(H['p'][i],2290) if k=='add_core'}
def project():
    world={};by=defaultdict(list)
    for i,modern in B['pe'].items():
        legacy=A['pe'][i]
        setup=modern.copy()
        tags=cores(B,i)
        if 'owner' in legacy:
            country=legacy['owner']
            faith=legacy['religion']
            faith={'tribalism':'survivalist','renewal':'renewal_cult','tengri':'survivalist'}.get(faith,faith)
            setup.update(owner=country,controller=country,culture=legacy['culture'],religion=faith,is_city='yes')
            tags=cores(A,i)
            if 'owner' not in modern:setup['trade_goods']=legacy['trade_goods']
        if 'owner' in setup:by[setup['owner']].append(i)
        world[i]=(setup,tags)
    capitals={}
    for tag,lands in sorted(by.items()):
        legacy=int(A['ce'].get(tag,{}).get('capital','0'))
        current=int(B['ce'][tag]['capital'])
        best=max(lands,key=lambda i:(sum(int(world[i][0][k]) for k in ['base_tax','base_production','base_manpower']),-i))
        capitals[tag]=legacy if legacy in lands else current if current in lands else best
    members=sorted({s for f,s,*_ in A['dip'] if f in ('SHA','NCR') and s in by})
    check(len(members)==34 and 'NCR' not in by and len(by)==262,'Unexpected 2282 map')
    return world,capitals,members
WORLD,CAPS,MEMBERS=project()
def dated(t,first,second):
    t=t.rstrip()
    match=re.search(r'(?m)^[ \t]*2282\.1\.1\s*=\s*\{',t)
    if match:
        depth=1
        for m in re.finditer(r'#[^\n]*|"[^"\n]*"|[{}]',t[match.end():]):
            depth+=(m[0]=='{')-(m[0]=='}')
            if not depth:
                i=match.end()+m.start()
                t=t[:i].rstrip()+'\n'+indent(first,'    ')+'\n'+t[i:]
                break
        check(depth==0,'Unclosed 2282 date')
    else:t+='\n\n'+block('2282.1.1',first)
    return t.rstrip()+'\n\n# Bookmark history only\n'+block('2290.1.1',second)
def history(src,out):
    for i,(start,tags) in WORLD.items():
        earlier=[];later=[]
        modern=B['pe'][i]
        for field in ['owner','controller','is_city','culture','religion','trade_goods']:
            if start.get(field)!=modern.get(field):
                earlier.append((field,start[field]))
                later.append((field,modern.get(field,'---')))
        for tag in sorted(cores(B,i)-tags):
            earlier.append(('remove_core',tag));later.append(('add_core',tag))
        for tag in sorted(tags-cores(B,i)):
            earlier.append(('add_core',tag));later.append(('remove_core',tag))
        if earlier:
            key=P[i]
            write(out/key,dated(raw(src/key),rows(earlier),rows(later)))
    for tag,cap in CAPS.items():
        standard=int(B['ce'][tag]['capital'])
        if cap!=standard:
            key=C[tag]
            t=raw(src/key)
            restore=f'capital = {standard}'
            if tag=='CAE':
                m=re.search(r'add_country_modifier\s*=\s*\{\s*name\s*=\s*arise_from_the_ashes\s*duration\s*=\s*18250\s*\}',t)
                check(m,'Caesar recovery bonus')
                t=t[:m.start()]+t[m.end():]
                restore+='\n'+dedent(m[0])
            write(out/key,dated(t,f'capital = {cap}',restore))
    relations=[]
    for f,s,kind in [('SHA',t,'cf_member') for t in MEMBERS]+[('CAE','WLS','march'),('BMW','WHC','vassal')]:
        relations.append(block('dependency',f'subject_type = {kind}\nfirst = {f}\nsecond = {s}\nstart_date = 2282.1.1\nend_date = 2289.12.31'))
    write(out/'history/diplomacy/Courier Federation.txt','\n'.join(relations))
    write(out/'common/bookmarks/2282 - The Courier.txt',block('bookmark','name = "CF_COURIER_NAME"\ndesc = "CF_COURIER_DESC"\ndate = 2282.1.1\ncountry = SHA\ncountry = CAE\ncountry = NVG\ncountry = ENC'))
def patch(src,out,key,items):
    t=raw(src/key)
    for a,b in items:
        check(t.count(a)==1,(key,a,t.count(a)))
        t=t.replace(a,b)
    write(out/key,t)

TYPE="""cf_member = {
    copy_from = default
    sprite = GFX_icon_vassal
    diplomacy_overlord_sprite = GFX_diplomacy_leadvassal
    diplomacy_subject_sprite = GFX_diplomacy_arevassal
    takes_diplo_slot = no
    joins_overlords_wars = yes
    overlord_protects_external = yes
    can_fight_independence_war = no
    overlord_can_attack = no
    can_be_annexed = no
    can_be_integrated = no
    can_transfer_in_peace = no
    can_release_in_peace = no
    has_power_projection = yes
    gets_help_with_rebels = yes
    relative_power_class = 1
    trust_on_start = 65
    base_liberty_desire = -15
    liberty_desire_development_ratio = 0.15
    forcelimit_to_overlord = 0.05
    pays_overlord = 0
    enforce_religion = no
    enforce_culture = no
    # Default has empty permissions for war, alliances, marriage and rivals.
}
"""
TRIGGERS="""
cf_leader = {
    has_global_flag = cf_courier_start
    OR = { tag = SHA tag = NCR }
    is_subject = no
}
cf_state = {
    has_global_flag = cf_courier_start
    is_subject_of_type = cf_member
    overlord = { cf_leader = yes }
}
cf_at_peace = {
    cf_state = yes
    is_at_war = no
    overlord = { is_at_war = no }
}
cf_ratified = {
    cf_leader = yes
    tag = NCR
    has_country_flag = cf_constitution
    has_reform = ncr_reform
}
cf_application_open = {
    OR = { has_country_flag = cf_vote has_country_flag = cf_accession }
}
cf_can_offer = {
    cf_ratified = yes
    is_at_war = no
    dip_power = 100
    NOT = { any_subject_country = { cf_application_open = yes } }
    event_target:current_subject = {
        is_subject_of = ROOT
        cf_at_peace = yes
        NOT = { has_country_flag = cf_notice }
        NOT = { liberty_desire = 50 }
        has_opinion = { who = ROOT value = 100 }
    }
}
cf_consents = {
    cf_at_peace = yes
    has_country_flag = cf_vote
    NOT = { has_country_flag = cf_notice }
    NOT = { liberty_desire = 50 }
    has_opinion = { who = NCR value = 100 }
    overlord = { cf_ratified = yes }
}
cf_finish = {
    cf_at_peace = yes
    has_country_flag = cf_accession
    had_country_flag = { flag = cf_accession days = 365 }
    NOT = { has_country_flag = cf_notice }
    NOT = { liberty_desire = 50 }
    has_opinion = { who = NCR value = 100 }
    overlord = { cf_ratified = yes dip_power = 100 }
}
cf_holds_outpost = {
    266 = {
        OR = {
            owned_by = ROOT
            owner = { is_subject_of = ROOT is_subject_of_type = cf_member }
        }
    }
}
"""
EFFECTS="""
cf_clear_application = {
    clr_country_flag = cf_vote
    clr_country_flag = cf_accession
}
cf_leave = {
    cf_clear_application = yes
    clr_country_flag = cf_notice
    overlord = { country_event = { id = cfed.6 } }
    grant_independence = yes
}
cf_monthly = {
    if = {
        limit = { OR = { cf_application_open = yes has_country_flag = cf_notice } }
        if = {
            limit = { NOT = { cf_state = yes } }
            cf_clear_application = yes
            clr_country_flag = cf_notice
        }
        else_if = {
            limit = { had_country_flag = { flag = cf_vote days = 120 } }
            clr_country_flag = cf_vote
        }
        else_if = {
            limit = { has_country_flag = cf_accession }
            if = {
                limit = { cf_finish = yes }
                cf_clear_application = yes
                overlord = {
                    add_dip_power = -100
                    inherit = ROOT
                }
            }
            else_if = {
                limit = {
                    OR = {
                        liberty_desire = 50
                        NOT = { has_opinion = { who = NCR value = 100 } }
                        NOT = { overlord = { cf_ratified = yes } }
                        had_country_flag = { flag = cf_accession days = 1095 }
                    }
                }
                cf_clear_application = yes
                overlord = { country_event = { id = cfed.5 } }
            }
        }
    }
    if = {
        limit = { cf_leader = yes has_country_flag = cf_memorial }
        if = {
            limit = {
                NOT = { cf_holds_outpost = yes }
                266 = { has_province_modifier = building_ranger_unification_statue }
            }
            clr_country_flag = cf_memorial
            266 = { remove_province_modifier = building_ranger_unification_statue }
            country_event = { id = cfed.12 }
        }
    }
}
"""
DECISIONS="""
country_decisions = {
    cf_unite = {
        major = yes
        potential = {
            cf_leader = yes
            tag = SHA
            NOT = { exists = NCR }
            NOT = { has_country_flag = cf_constitution }
        }
        provinces_to_highlight = {
            OR = { province_id = 1202 province_id = 1207 province_id = 409 province_id = 1122 province_id = 1221 }
        }
        allow = {
            is_at_war = no
            years_of_income = 1
            @CITIES@
        }
        effect = {
            apply_regional_tag_cost = yes
            set_country_flag = cf_constitution
            change_tag = NCR
            change_government = republic
            add_government_reform = ncr_reform
            add_prestige = 25
            country_event = { id = cfed.1 }
        }
        ai_will_do = { factor = 1 }
    }
    cf_leave_compact = {
        potential = { cf_state = yes overlord = { tag = SHA } }
        allow = { cf_at_peace = yes }
        effect = { cf_leave = yes }
        ai_will_do = { factor = 1 modifier = { factor = 0 NOT = { liberty_desire = 90 } } }
    }
    cf_file_notice = {
        potential = {
            cf_state = yes
            overlord = { tag = NCR }
            NOT = { has_country_flag = cf_notice }
        }
        allow = { cf_at_peace = yes stability = 1 adm_power = 100 }
        effect = {
            cf_clear_application = yes
            set_country_flag = cf_notice
            overlord = { country_event = { id = cfed.7 } }
        }
        ai_will_do = { factor = 1 modifier = { factor = 0 NOT = { liberty_desire = 95 } } }
    }
    cf_complete_exit = {
        potential = { cf_state = yes has_country_flag = cf_notice overlord = { tag = NCR } }
        allow = {
            cf_at_peace = yes stability = 1 adm_power = 100
            had_country_flag = { flag = cf_notice days = 365 }
        }
        effect = { add_adm_power = -100 cf_leave = yes }
        ai_will_do = { factor = 1 modifier = { factor = 0 NOT = { liberty_desire = 90 } } }
    }
    cf_rescind = {
        potential = { cf_state = yes has_country_flag = cf_notice }
        allow = { always = yes }
        effect = { clr_country_flag = cf_notice }
        ai_will_do = { factor = 1 modifier = { factor = 0 liberty_desire = 90 } }
    }
    cf_withdraw = {
        potential = { cf_state = yes has_country_flag = cf_accession }
        allow = { always = yes }
        effect = {
            cf_clear_application = yes
            overlord = { country_event = { id = cfed.5 } }
        }
        ai_will_do = { factor = 0 }
    }
    cf_treaty = {
        potential = {
            cf_leader = yes
            NOT = { has_global_flag = cf_treaty_settled }
        }
        allow = { is_at_war = no cf_holds_outpost = yes years_of_income = 2 }
        effect = { country_event = { id = cfed.11 } }
        ai_will_do = { factor = 1 }
    }
}
""".replace('@CITIES@','\n            '.join(f'{i} = {{ OR = {{ owned_by = ROOT owner = {{ is_subject_of = ROOT is_subject_of_type = cf_member }} }} }}' for i in [1202,1207,409,1122,1221]))
OPTION="""
    option = {
        name = cf_invite
        trigger = { cf_can_offer = yes }
        if = {
            limit = { cf_can_offer = yes }
            event_target:current_subject = {
                set_country_flag = cf_vote
                country_event = { id = cfed.2 }
            }
        }
    }
    option = {
        name = cf_terms
        trigger = {
            cf_ratified = yes
            event_target:current_subject = { cf_state = yes is_subject_of = ROOT }
            NOT = { cf_can_offer = yes }
        }
        country_event = { id = cfed.3 }
    }
    option = {
        name = cf_cancel
        trigger = {
            cf_ratified = yes
            event_target:current_subject = { is_subject_of = ROOT cf_application_open = yes }
        }
        if = {
            limit = { event_target:current_subject = { is_subject_of = ROOT cf_state = yes } }
            event_target:current_subject = { cf_clear_application = yes }
        }
    }
"""
def transitions(src,out):
    t=raw(src/'common/subject_types/00_subject_types.txt')
    write(out/'common/subject_types/00_subject_types.txt',t.replace('hegemonic_vassal = {}','hegemonic_vassal = {}\ncf_member = {}')+'\n'+TYPE)
    patch(src,out,'common/new_diplomatic_actions/03_relation.txt',[
        ('is_subject_of_type = hegemonic_vassal','is_subject_of_type = hegemonic_vassal\n                is_subject_of_type = cf_member'),
        ('NOT = { is_subject_of_type = personal_union }','NOT = { is_subject_of_type = personal_union }\n            NOT = { is_subject_of_type = cf_member }')])
    patch(src,out,'events/System - Subject Management.txt',[
        ('NOT = { is_subject_of_type = hegemonic_vassal }','NOT = { is_subject_of_type = hegemonic_vassal }\n                NOT = { is_subject_of_type = cf_member }'),
        ('    # Subject Investment',OPTION+'\n    # Subject Investment')])
    patch(src,out,'events/Script - Startup.txt',[('set_global_flag = completed_startup','''set_global_flag = completed_startup
        if = {
            limit = { is_year = 2282 NOT = { is_year = 2290 } exists = SHA NOT = { exists = NCR } }
            set_global_flag = cf_courier_start
            SHA = { country_event = { id = cfed.10 days = 10 } }
        }''')])
    patch(src,out,'common/on_actions/00_on_actions.txt',[('on_monthly_pulse = {','on_monthly_pulse = {\n    if = { limit = { has_global_flag = cf_courier_start } cf_monthly = yes }')])
    patch(src,out,'decisions/Flavour - New California Republic.txt',[('unify_the_republic = {\n\t\tpotential = {','unify_the_republic = {\n\t\tpotential = {\n            NOT = { has_global_flag = cf_courier_start }')])
    patch(src,out,'common/scripted_triggers/Triggers - Nations.txt',[('is_unswitchable_nation = {\n    OR = {','is_unswitchable_nation = {\n    OR = {\n        cf_leader = yes\n        cf_state = yes')])

    write(out/'common/scripted_triggers/cf_courier.txt',TRIGGERS)
    write(out/'common/scripted_effects/cf_courier.txt',EFFECTS)
    write(out/'decisions/Courier Federation.txt',DECISIONS)

# Keep named controls intact for the C++ interface. Only relocate the hit areas
# and decorations. Match the layout shipped in the local Inca installation.
LAYOUT={
 'menubar.gui':{'menubar_floating_bg_2':(-407,-36),'floating_number_2':(-408,-18),'f_button_2':(-405,-58),'hre_strip_glow':(-406,-58)},
 'macrobuildinterface_override.gui':{'hre_button':(298,-6)}
}
def protect(src,out):
    # The original conversion has no empire to dissolve. Only change the UI.

    check(not txt(src/'history/diplomacy/HRE.txt').strip(),'HRE history unexpectedly active')
    for name,widgets in LAYOUT.items():
        key='interface/'+name
        check(not (src/key).exists(),key)
        t=raw(g/key)
        for widget,(x,y) in widgets.items():
            match=r'(\bname\s*=\s*"'+widget+r'"\s*(?:spriteType\s*=\s*"[^"]+"\s*)?position\s*=\s*\{\s*x\s*=\s*'+str(x)+r'\s+y\s*=\s*)'+str(y)+r'(?=\s*\})'
            t,n=re.subn(match,lambda m:m[1]+'-16000',t)
            check(n==1,widget)
        if 'hre_button' in widgets:
            check(t.count('shortcut = "c"')==1,'Unexpected shortcut')
            t=t.replace('shortcut = "c"','# No imperial diplomacy shortcut in the Wasteland.')
        write(out/key,t)

LABELS={
'CF_COURIER_NAME':'The Courier',
'CF_COURIER_DESC':"A shipment from the Mojave Express has gone missing. In New Vegas, Robert House waits for a chip that could decide the future of the Strip. Shady Sands leads a federation of fiercely independent states. Its garrison at Camp McCarren holds Hoover Dam, and Caesar commands a vast frontier from Phoenix. Across the Divide, the Chicago Enclave has plans of its own. The year is 2282. What happens next is up to you.",
'cf_member':'Federal State','cf_member_title':'Federal State','cf_member_plural':'Federal States','cf_member_title_plural':'Federal States','cf_member_is_our':'Federal State','cf_member_long_desc':'Federal states govern themselves and fight alongside the federal capital. They can leave at peace. After ratification each state may separately consent to admission.',
'cf_unite_title':'Ratify the New California Republic',
'cf_unite_desc':'Unite Shady Sands, the Hub, the Boneyard, Dayglow and Maxson under a republican constitution. Federal control counts. Spend one year of income and retain the separate governments of every member state.',
'cf_leave_compact_title':'Leave the Shady Sands compact',
'cf_leave_compact_desc':'Withdraw at peace. Our government keeps its land, loses federal protection and can pursue its own wars.',
'cf_file_notice_title':'Give notice of secession',
'cf_file_notice_desc':'Notify the NCR and cancel any pending admission. After 365 days both sides must be at peace and we must have at least 1 stability. Completing secession costs 100 administrative power.',
'cf_complete_exit_title':'Complete secession from the NCR',
'cf_complete_exit_desc':'After a year of notice, spend 100 administrative power to end our membership and assume responsibility for our own defense.',
'cf_rescind_title':'Rescind our secession notice',
'cf_rescind_desc':'Remain in the federation. A future bid to leave will require a new notice period.',
'cf_withdraw_title':'Withdraw consent to admission',
'cf_withdraw_desc':'Stop the current integration process. We remain a self-governing federal state.',
'cf_treaty_title':'Renew the Ranger Unification Treaty',
'cf_treaty_desc':'Meet the Desert Rangers at Mojave Outpost. The site must be under federal control. Reserve two years of income for a permanent memorial or decline the proposal.',
'cf_invite':'Invite [current_subject.GetName] to join the NCR directly',
'cf_terms':'Review admission requirements and pending votes',
'cf_cancel':'Cancel this admission process',
'cf_courier_ruler':'Give the keys to Courier Six.',
'cf_ok':'Understood.',
'cf_status':'The federal compact',
}
EVENTS=['namespace = cfed\n']
def opt(key,text,script=''):
    LABELS[key]=text
    return block('option','name = '+key+'\n'+script)
def event(n,title,desc,opts='',extra='',pic='TERMINAL_eventPicture'):
    k='cfed.'+str(n)
    LABELS[k+'.t']=title;LABELS[k+'.d']=desc
    body=f'id = {k}\ntitle = {k}.t\ndesc = {k}.d\npicture = {pic}\nis_triggered_only = yes\n'+extra+'\n'+(opts or 'option = { name = cf_ok }')
    EVENTS.append(block('country_event',body))
event(1,'A republic of states','The five delegations have ratified the constitution. Shady Sands now speaks for the New California Republic. Each state keeps its own government. In diplomacy, use Administrate Subject to invite one state at a time to vote on direct admission. A state can refuse or withdraw its consent. Secession now requires a year of notice.',pic='NCR_STATUE_eventPicture')
event(2,'A vote on direct admission','The NCR has invited us to merge our country into the Republic. We may keep our own government and remain under federal protection. Acceptance starts a year of review. We can withdraw before admission. Completion transfers our country to the NCR and ends play as this state.',
opt('cf_decline','Keep our state government.',"""
    ai_chance = { factor = 40 }
    if = {
        limit = { has_country_flag = cf_vote }
        cf_clear_application = yes
        if = { limit = { cf_state = yes } overlord = { country_event = { id = cfed.5 } } }
    }""")+
opt('cf_accept','Consent to integration after one year.',"""
    trigger = { cf_consents = yes }
    ai_chance = { factor = 60 }
    if = {
        limit = { cf_consents = yes }
        clr_country_flag = cf_vote
        set_country_flag = cf_accession
        overlord = { country_event = { id = cfed.4 } }
    }"""),'trigger = { has_country_flag = cf_vote cf_state = yes }')
event(3,'Federal admission rules','Only one state may consider admission at a time. Both sides must be at peace. The member needs at least +100 opinion of the NCR, liberty desire below 50% and no secession notice. Keep 100 diplomatic power for completion. Votes expire after 120 days. A favorable vote starts a 365-day review. War or low funds can delay admission, up to three years after consent.')
event(4,'[From.GetName] votes for admission','The vote passed. The member can still withdraw. Keep 100 diplomatic power available and maintain relations through the year of review. The other states retain their governments.')
event(5,'Admission halted','[From.GetName] will remain a federal state. The vote was declined, consent was withdrawn or the admission terms are no longer satisfied. No diplomatic power has been spent.')
event(6,'A state leaves the federation','[From.GetName] is withdrawing from the federal compact. Its government now directs its own foreign policy. The other members remain bound by the compact.')
event(7,'Secession notice','[From.GetName] has filed notice of secession. The member remains under federal protection for at least a year and may still withdraw its notice.')
event(10,'The roads out of Shady Sands','Reports from Camp McCarren describe more Legion scouts along the Colorado. The quartermaster wants a larger field army. Delegates from the coast want the same money for wells, roads and workshops. Which program should receive the next twenty-five years of funding?',
opt('cf_east','Supply the Mojave front.','add_country_modifier = { name = mojave_focus duration = 9125 } ai_chance = { factor = 55 }')+
opt('cf_west','Build up the West Coast.','add_country_modifier = { name = west_coast_focus duration = 9125 } ai_chance = { factor = 45 }'),
'trigger = { cf_leader = yes }\nfire_only_once = yes',pic='NCR_STATUE_eventPicture')
event(11,'The handshake at Mojave Outpost','The Desert Rangers want the old agreement carved in stone above the highway. Camp McCarren promises to keep the road open. The monument will stand for as long as a federal government holds the outpost.',
opt('cf_postpone','Leave the proposal on the table.','ai_chance = { factor = 0 }')+
opt('cf_renew','Fund the memorial with two years of income.',"""
    trigger = { cf_holds_outpost = yes years_of_income = 2 }
    ai_chance = { factor = 75 }
    if = {
        limit = {
            cf_leader = yes cf_holds_outpost = yes years_of_income = 2
            NOT = { has_global_flag = cf_treaty_settled }
        }
        set_global_flag = cf_treaty_settled
        set_country_flag = cf_memorial
        add_years_of_income = -2
        266 = { add_permanent_province_modifier = { name = building_ranger_unification_statue duration = -1 } }
    }""")+
opt('cf_retire','Let the treaty lapse.','set_global_flag = cf_treaty_settled add_prestige = -10 ai_chance = { factor = 25 }'),
'trigger = { cf_leader = yes NOT = { has_global_flag = cf_treaty_settled } }',pic='NCR_STATUE_eventPicture')
event(12,'The highway falls silent','The Mojave Outpost has passed out of federal hands. The Ranger monument no longer guards the road. The government must find another way to supply the frontier.',pic='NCR_STATUE_eventPicture')
def story(src,out):
    k='events/Flavour - The Courier.txt'
    t=raw(src/k)
    check(t.count('is_emperor = yes')==2,'Courier branch')
    t=t.replace('is_emperor = yes','OR = { cf_leader = yes AND = { NOT = { has_global_flag = cf_courier_start } is_emperor = yes } }')
    t=t.replace('name = courier.1.option.a','name = courier.1.option.a\n        trigger = { OR = { NOT = { has_global_flag = cf_courier_start } any_country = { cf_leader = yes } } }')
    t=t.replace('name = courier.1.option.b','name = courier.1.option.b\n        trigger = { OR = { NOT = { has_global_flag = cf_courier_start } exists = CAE } }')
    write(out/k,t)
    k='events/Flavour - New Vegas.txt'
    t=raw(src/k)
    check(t.count('has_reform = ncr_reform')==2 and t.count('war_with = NCR')==1,'Vegas')
    write(out/k,t.replace('has_reform = ncr_reform','OR = { has_reform = ncr_reform cf_leader = yes }').replace('war_with = NCR','OR = { war_with = NCR AND = { has_global_flag = cf_courier_start war_with = SHA } }'))
    anchor='    option = {\n\t\tname = fallout_government_succession.4.option.a'
    patch(src,out,'events/System - Government - Succession.txt',[(anchor,"""    option = {
        name = cf_courier_ruler
        trigger = {
            has_global_flag = cf_courier_start
            tag = NVG
            has_reform = independent_vegas_reform
            has_country_modifier = power_of_the_courier
            NOT = { has_country_flag = courier_rules_vegas }
        }
        set_country_flag = courier_rules_vegas
        define_ruler = { name = "Courier" dynasty = "Six" adm = 6 dip = 6 mil = 6 age = 25 claim = 100 }
    }
"""+anchor)])
    write(out/'events/Courier Federation.txt','\n'.join(EVENTS))
    loc='l_english:\n'+'\n'.join(f' {key}:0 "{value}"' for key,value in LABELS.items())+'\n'
    write(out/'localisation/cf_courier_l_english.yml',loc.replace('\n','\r\n').encode('utf-8-sig'))

history(base,base)
transitions(base,base)
protect(base,base)
story(base,base)
def fingerprint(p):
    return p.relative_to(base).as_posix(),digest(p.read_bytes())
with ThreadPoolExecutor(8) as pool:
    hashes=dict(pool.map(fingerprint,[p for p in base.rglob('*') if p.is_file()]))
total=digest(''.join(k+' '+hashes[k]+'\n' for k in sorted(hashes)).encode())
print(len(hashes),'files. SHA-256 tree',total)
check(len(hashes)==6173 and total=="0432902beb974a349e6adbf85ec8519c4aa55fbb276a4f6968dad095983bb747",'Files differ from the tested build. Do not install. Check Steam and game versions.')
with base.with_suffix('.mod').open('xb') as launcher:
    launcher.write((base/'descriptor.mod').read_bytes()+b'path="mod/WWCourier"\r\n')
print('Verified. Install the two items inside',base.parent)
