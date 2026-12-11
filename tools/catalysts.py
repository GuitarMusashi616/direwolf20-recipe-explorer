"""Recipe type -> (display name, catalyst items). Heuristic plus manual overrides."""
import re

# Manual overrides: type -> list of catalyst item ids (first = main)
MANUAL = {
    'minecraft:crafting_shaped': ['minecraft:crafting_table'],
    'minecraft:crafting_shapeless': ['minecraft:crafting_table'],
    'minecraft:smelting': ['minecraft:furnace'],
    'minecraft:blasting': ['minecraft:blast_furnace'],
    'minecraft:smoking': ['minecraft:smoker'],
    'minecraft:campfire_cooking': ['minecraft:campfire', 'minecraft:soul_campfire'],
    'minecraft:stonecutting': ['minecraft:stonecutter'],
    'minecraft:smithing_transform': ['minecraft:smithing_table'],
    'minecraft:smithing_trim': ['minecraft:smithing_table'],
    'mekanism:crushing': ['mekanism:crusher'],
    'mekanism:enriching': ['mekanism:enrichment_chamber'],
    'mekanism:smelting': ['mekanism:energized_smelter'],
    'mekanism:sawing': ['mekanism:precision_sawmill'],
    'mekanism:painting': ['mekanism:painting_machine'],
    'mekanism:pigment_extracting': ['mekanism:pigment_extractor'],
    'mekanism:pigment_mixing': ['mekanism:pigment_mixer'],
    'mekanism:injecting': ['mekanism:chemical_injection_chamber'],
    'mekanism:purifying': ['mekanism:purification_chamber'],
    'mekanism:combining': ['mekanism:combiner'],
    'mekanism:metallurgic_infusing': ['mekanism:metallurgic_infuser'],
    'mekanism:dissolution': ['mekanism:chemical_dissolution_chamber'],
    'mekanism:oxidizing': ['mekanism:chemical_oxidizer'],
    'mekanism:chemical_infusing': ['mekanism:chemical_infuser'],
    'mekanism:chemical_conversion': ['mekanism:chemical_infuser'],
    'mekanism:nucleosynthesizing': ['mekanism:antiprotonic_nucleosynthesizer'],
    'mekanism:rotary': ['mekanism:rotary_condensentrator'],
    'mekanism:reaction': ['mekanism:pressurized_reaction_chamber'],
    'mekanism:crystallizing': ['mekanism:chemical_crystallizer'],
    'mekanism:washing': ['mekanism:chemical_washer'],
    'mekanism:compressing': ['mekanism:osmium_compressor'],
    'mekanism:separating': ['mekanism:electrolytic_separator'],
    'mekanism:evaporating': ['mekanism:thermal_evaporation_controller'],
    'mekanism:centrifuging': ['mekanism:isotopic_centrifuge'],
    'mekanism:activating': ['mekanism:solar_neutron_activator'],
    'mekanism:energy_conversion': ['mekanism:energy_tablet'],
    'mekanismtools:paxel': ['minecraft:crafting_table'],
    'create:milling': ['create:millstone'],
    'create:crushing': ['create:crushing_wheel'],
    'create:pressing': ['create:mechanical_press'],
    'create:compacting': ['create:mechanical_press', 'create:basin'],
    'create:mixing': ['create:mechanical_mixer', 'create:basin'],
    'create:deploying': ['create:deployer'],
    'create:item_application': ['create:deployer'],
    'create:cutting': ['create:mechanical_saw'],
    'create:splashing': ['create:encased_fan'],
    'create:haunting': ['create:encased_fan'],
    'create:filling': ['create:spout'],
    'create:emptying': ['create:item_drain'],
    'create:sequenced_assembly': ['create:deployer', 'create:mechanical_press', 'create:spout', 'create:mechanical_saw'],
    'create:mechanical_crafting': ['create:mechanical_crafter'],
    'create:sandpaper_polishing': ['create:sand_paper'],
    'ae2:inscriber': ['ae2:inscriber'],
    'ae2:charger': ['ae2:charger'],
    'ae2:transform': ['minecraft:water_bucket'],
    'ae2:entropy': ['ae2:entropy_manipulator'],
    'ae2:matter_cannon': ['ae2:matter_cannon'],
    'extendedae:crystal_assembler': ['extendedae:crystal_assembler'],
    'extendedae:circuit_cutter': ['extendedae:circuit_cutter'],
    'extendedae:crystal_fixer': ['extendedae:crystal_fixer'],
    'advanced_ae:reaction': ['advanced_ae:reaction_chamber'],
    'farmersdelight:cutting': ['farmersdelight:cutting_board'],
    'farmersdelight:cooking': ['farmersdelight:cooking_pot'],
    'occultism:ritual': ['occultism:golden_sacrificial_bowl'],
    'occultism:spirit_fire': ['occultism:spirit_attuned_crystal'],
    'occultism:crushing': ['occultism:dimensional_mineshaft'],
    'occultism:miner': ['occultism:dimensional_mineshaft'],
    'ars_nouveau:enchanting_apparatus': ['ars_nouveau:enchanting_apparatus', 'ars_nouveau:arcane_core'],
    'ars_nouveau:enchantment': ['ars_nouveau:enchanting_apparatus'],
    'ars_nouveau:imbuement': ['ars_nouveau:imbuement_chamber'],
    'ars_nouveau:glyph': ['ars_nouveau:scribes_table'],
    'ars_nouveau:crush': ['ars_nouveau:glyph_crush'],
    'ars_nouveau:caster_tome': ['ars_nouveau:scribes_table'],
    'theurgy:reformation': ['theurgy:reformation_target_pedestal', 'theurgy:sulfuric_flux_emitter'],
    'theurgy:liquefaction': ['theurgy:liquefaction_cauldron'],
    'theurgy:incubation': ['theurgy:incubator'],
    'theurgy:fermentation': ['theurgy:fermentation_vat'],
    'theurgy:calcination': ['theurgy:calcination_oven'],
    'theurgy:distillation': ['theurgy:distiller'],
    'theurgy:digestion': ['theurgy:digestion_vat'],
    'theurgy:accumulation': ['theurgy:salammoniac_accumulator'],
    'enderio:alloy_smelting': ['enderio:alloy_smelter'],
    'enderio:sag_milling': ['enderio:sag_mill'],
    'enderio:painting': ['enderio:painting_machine'],
    'enderio:soul_binding': ['enderio:soul_binder'],
    'enderio:enchanting': ['enderio:enchanter'],
    'enderio:slicing': ['enderio:slice_and_splice'],
    'enderio:vat_fermenting': ['enderio:vat'],
    'enderio:tank': ['enderio:fluid_tank', 'enderio:pressurized_fluid_tank'],
    'enderio:fire_crafting': ['minecraft:flint_and_steel'],
    'oritech:pulverizer': ['oritech:pulverizer_block'],
    'oritech:grinder': ['oritech:fragment_forge_block'],
    'oritech:assembler': ['oritech:assembler_block'],
    'oritech:centrifuge': ['oritech:centrifuge_block'],
    'oritech:centrifuge_fluid': ['oritech:centrifuge_block'],
    'oritech:atomic_forge': ['oritech:atomic_forge_block'],
    'oritech:foundry': ['oritech:foundry_block'],
    'oritech:refinery': ['oritech:refinery_block'],
    'oritech:particle_collision': ['oritech:accelerator_controller'],
    'oritech:cooler': ['oritech:cooler_block'],
    'oritech:laser': ['oritech:laser_arm_block'],
    'oritech:deep_drill': ['oritech:deep_drill_block'],
    'oritech:fuel_generator': ['oritech:fuel_generator_block'],
    'oritech:bio_generator': ['oritech:bio_generator_block'],
    'oritech:lava_generator': ['oritech:lava_generator_block'],
    'oritech:steam_engine': ['oritech:steam_engine_block'],
    'oritech:reactor': ['oritech:reactor_controller'],
    'integrateddynamics:squeezer': ['integrateddynamics:squeezer'],
    'integrateddynamics:mechanical_squeezer': ['integrateddynamics:mechanical_squeezer'],
    'integrateddynamics:drying_basin': ['integrateddynamics:drying_basin'],
    'integrateddynamics:mechanical_drying_basin': ['integrateddynamics:mechanical_drying_basin'],
    'industrialforegoing:dissolution_chamber': ['industrialforegoing:dissolution_chamber'],
    'industrialforegoing:laser_drill_ore': ['industrialforegoing:ore_laser_base', 'industrialforegoing:laser_drill'],
    'industrialforegoing:laser_drill_fluid': ['industrialforegoing:fluid_laser_base', 'industrialforegoing:laser_drill'],
    'industrialforegoing:fluid_extractor': ['industrialforegoing:fluid_extractor'],
    'industrialforegoing:stonework_generate': ['industrialforegoing:material_stonework_factory'],
    'industrialforegoing:crusher': ['industrialforegoing:material_stonework_factory'],
    'railcraft:crusher': ['railcraft:crusher'],
    'railcraft:rolling': ['railcraft:manual_rolling_machine', 'railcraft:powered_rolling_machine'],
    'railcraft:blasting': ['railcraft:blast_furnace_bricks'],
    'railcraft:coking': ['railcraft:coke_oven_bricks'],
    'pneumaticcraft:pressure_chamber': ['pneumaticcraft:pressure_chamber_wall', 'pneumaticcraft:pressure_chamber_valve'],
    'pneumaticcraft:thermo_plant': ['pneumaticcraft:thermopneumatic_processing_plant'],
    'pneumaticcraft:refinery': ['pneumaticcraft:refinery'],
    'pneumaticcraft:assembly_laser': ['pneumaticcraft:assembly_laser'],
    'pneumaticcraft:assembly_drill': ['pneumaticcraft:assembly_drill'],
    'pneumaticcraft:fluid_mixer': ['pneumaticcraft:fluid_mixer'],
    'pneumaticcraft:explosion_crafting': ['minecraft:tnt'],
    'pneumaticcraft:heat_frame_cooling': ['pneumaticcraft:heat_frame'],
    'pneumaticcraft:amadron': ['pneumaticcraft:amadron_tablet'],
    'pneumaticcraft:crafting_shaped_pressurizable': ['minecraft:crafting_table'],
    'pneumaticcraft:compressor_upgrade_crafting': ['minecraft:crafting_table'],
    'powah:energizing': ['powah:energizing_orb', 'powah:energizing_rod_starter'],
    'evilcraft:blood_infuser': ['evilcraft:blood_infuser'],
    'evilcraft:environmental_accumulator': ['evilcraft:environmental_accumulator'],
    'productivetrees:sawmill': ['productivetrees:sawmill'],
    'productivemetalworks:item_melting': ['productivemetalworks:foundry_controller'],
    'productivemetalworks:item_casting': ['productivemetalworks:casting_table'],
    'productivemetalworks:block_casting': ['productivemetalworks:casting_basin'],
    'productivemetalworks:fluid_alloying': ['productivemetalworks:foundry_controller'],
    'twilightforest:uncrafting': ['twilightforest:uncrafting_table'],
    'xycraft_machines:extractor': ['xycraft_machines:extractor'],
    'xycraft_machines:refinery': ['xycraft_machines:refinery'],
    'bigreactors:fluidizersolid': ['bigreactors:fluidizer_controller'],
    'bigreactors:fluidizersolidmixing': ['bigreactors:fluidizer_controller'],
    'bigreactors:fluidizerfluidmixing': ['bigreactors:fluidizer_controller'],
    'bigreactors:reprocessor': ['bigreactors:reprocessor_controller'],
    'immersiveengineering:alloy': ['immersiveengineering:alloybrick'],
    'immersiveengineering:arc_furnace': ['immersiveengineering:arc_furnace'],
    'immersiveengineering:crusher': ['immersiveengineering:crusher'],
    'apothic_enchanting:infusion': ['minecraft:enchanting_table'],
    'apothic_enchanting:keep_nbt_infusion': ['minecraft:enchanting_table'],
    'irons_spellbooks:alchemist_cauldron_brew': ['irons_spellbooks:alchemist_cauldron'],
    'irons_spellbooks:alchemist_cauldron_fill': ['irons_spellbooks:alchemist_cauldron'],
    'irons_spellbooks:alchemist_cauldron_empty': ['irons_spellbooks:alchemist_cauldron'],
    'jumbofurnace:jumbo_smelting': ['jumbofurnace:jumbo_furnace'],
    'morered:soldering': ['morered:soldering_table'],
    'sushigocrafting:cutting_board': ['sushigocrafting:cutting_board'],
    'sushigocrafting:fermenting_barrel': ['sushigocrafting:fermentation_barrel'],
    'ironfurnaces:generator_blasting': ['ironfurnaces:iron_furnace'],
    'geore:furnace': ['minecraft:furnace'],
    'geore:blasting': ['minecraft:blast_furnace'],
    'justdirethings:goospread': ['justdirethings:gooblock_tier1'],
    'justdirethings:goospread_tag': ['justdirethings:gooblock_tier1'],
    'justdirethings:fluiddrop': ['minecraft:bucket'],
    'cookingforblockheads:toaster': ['cookingforblockheads:toaster'],
    'chipped:workbench': ['chipped:botanist_workbench'],
    'domum_ornamentum:architects_cutter': ['domum_ornamentum:architectscutter'],
    'framedblocks:frame': ['framedblocks:framing_saw'],
    'farmingforblockheads:market': ['farmingforblockheads:market'],
    'treetap:tap_extract': ['treetap:tap'],
    'stellaris:fuel_refinery': ['stellaris:fuel_refinery'],
    'stellaris:rocket_station': ['stellaris:rocket_station'],
    'stellaris:water_seperator': ['stellaris:water_separator'],
    'energizedpower:assembling_machine': ['energizedpower:assembling_machine'],
    'energizedpower:alloy_furnace': ['energizedpower:alloy_furnace'],
    'energizedpower:filtration_plant': ['energizedpower:filtration_plant'],
    'compactcrafting:miniaturization': ['compactcrafting:field_projector'],
    'malum:spirit_infusion': ['malum:spirit_altar'],
    'forestry:carpenter': ['forestry:carpenter'],
    'auroral:basin_infusion': ['auroral:basin'],
    'sfm:printing_press': ['sfm:printing_press'],
    'actuallyadditions:empowering': ['actuallyadditions:empowerer'],
    'thermal:pulverizer': ['thermal:machine_pulverizer'],
    'mob_grinding_utils:beheading': ['mob_grinding_utils:saw'],
    'gateways:gate_recipe': ['minecraft:crafting_table'],
    'draconicevolution:fusion_crafting': ['draconicevolution:crafting_core'],
    'mysticalagriculture:awakening': ['mysticalagriculture:awakening_altar'],
    'mysticalagriculture:infusion': ['mysticalagriculture:infusion_altar'],
    'botanypots:crop': ['botanypots:terracotta_botany_pot'],
    'occultism:crystallize': ['occultism:spirit_attuned_crystal'],
    'occultism:spirit_trade': ['occultism:spirit_attuned_crystal'],
    'ars_nouveau:dye': ['minecraft:crafting_table'],
    'ars_nouveau:spell_write': ['ars_nouveau:scribes_table'],
    'ars_nouveau:scry_ritual': ['ars_nouveau:ritual_scrying'],
    'ars_nouveau:summon_ritual': ['ars_nouveau:ritual_brazier'],
    'ars_nouveau:prestidigitation': ['ars_nouveau:scribes_table'],
    'ae2:storage_cell_disassembly': [],
    'ae2:facade': ['minecraft:crafting_table'],
    'farmersdelight:dough': ['minecraft:crafting_table'],
    'farmersdelight:food_serving': ['minecraft:crafting_table'],
    'mekanismtools:banner_shield': ['minecraft:crafting_table'],
    'minecolonies:composting': ['minecolonies:barrel_block'],
    'nep:module_status': [],
    'productivetrees:tree_pollination': [],
    'mob_grinding_utils:solidify': ['mob_grinding_utils:xpsolidifier'],
    'mob_grinding_utils:chicken_feed': ['minecraft:crafting_table'],
    'bigreactors:fluidizersolid': ['bigreactors:fluidizercontroller'],
    'bigreactors:fluidizersolidmixing': ['bigreactors:fluidizercontroller'],
    'bigreactors:fluidizerfluidmixing': ['bigreactors:fluidizercontroller'],
    'bigreactors:reprocessor': ['bigreactors:reprocessorcontroller'],
    'theurgy:accumulation': ['theurgy:sal_ammoniac_accumulator'],
    'auroral:basin_infusion': ['auroral:glacial_basin'],
    'xycraft_machines:refinery': [],
    'statues:loot': [],
    'justdirethings:ability': [],
    'mekanism:mek_data': ['minecraft:crafting_table'],
    'mekanism:bin_extract': ['minecraft:crafting_table'],
    'mekanism:bin_insert': ['minecraft:crafting_table'],
    'theurgy:divination_rod': ['minecraft:crafting_table'],
    'theurgy:catalysation': ['theurgy:mercury_catalyst'],
    'apothic_spawners:spawner_modifier': ['minecraft:spawner'],
    'evilcraft:environmental_accumulator_biome_extract': ['evilcraft:environmental_accumulator'],
    'pneumaticcraft:heat_properties': [],
    'pneumaticcraft:fuel_quality': [],
    'pneumaticcraft:pressure_chamber_enchanting': ['pneumaticcraft:pressure_chamber_wall'],
    'pneumaticcraft:pressure_chamber_disenchanting': ['pneumaticcraft:pressure_chamber_wall'],
    'rftoolsutility:spawner': ['rftoolsutility:spawner'],
    'oritech:augment_data': ['oritech:augment_application_block'],
    'twilightforest:drying': ['minecraft:crafting_table'],
}

CRAFTING_LIKE = re.compile(r'crafting|shaped|shapeless|upgrade|_recipe$|copy|clear|combine|dye|recolou?r|impostor|transform_sh|premade|keep_colour|smithing|disassembly|painting|ticket|repair|_tie$|tag_filter|reset|module|colour$|^disk$|paxel|bank_link|facade|pigment_jar|fluid_tank|material|toggle|from_chest|backpack|ender_linker|guide_book|printout|empty$|head_cut|zero_waste')


def guess(rtype, items_by_ns, lang):
    ns, path = rtype.split(':', 1) if ':' in rtype else ('minecraft', rtype)
    if rtype in MANUAL:
        return [x for x in MANUAL[rtype]]
    if CRAFTING_LIKE.search(path):
        if 'smithing' in path:
            return ['minecraft:smithing_table']
        return ['minecraft:crafting_table']
    # token heuristic: crushing -> crusher, crush; sawing -> saw; etc.
    stems = set()
    for tok in re.split(r'[_/]', path):
        if len(tok) < 3:
            continue
        stems.add(tok)
        for suf, rep in (('ing', ''), ('ing', 'er'), ('ing', 'e'), ('ing', 'or'), ('ion', 'or'), ('ion', 'er'), ('ation', 'or'), ('ation', 'er'), ('y', 'ier')):
            if tok.endswith(suf):
                stems.add(tok[:-len(suf)] + rep)
    best, bs = None, 0
    for it in items_by_ns.get(ns, ()):
        ip = it.split(':', 1)[1]
        toks = set(re.split(r'[_/]', ip))
        sc = 0
        for st in stems:
            if st in toks:
                sc += 3
            elif any(t.startswith(st[:5]) and len(st) >= 5 for t in toks):
                sc += 1
        if sc and ('block' in toks or 'controller' in toks or 'machine' in toks):
            sc += 0.5
        sc -= len(toks) * 0.1
        if sc > bs:
            best, bs = it, sc
    return [best] if best and bs >= 1 else []


def type_name(rtype, lang):
    ns, path = rtype.split(':', 1) if ':' in rtype else ('minecraft', rtype)
    cands = ['emi.category.%s.%s' % (ns, path.replace('/', '.')), 'jei.category.%s.%s' % (ns, path),
             'gui.jei.category.%s' % path, '%s.recipe.%s' % (ns, path), 'jei.%s.%s' % (ns, path),
             'recipe_type.%s.%s' % (ns, path), 'gui.%s.%s' % (ns, path), 'container.%s.%s' % (ns, path)]
    for c in cands:
        if c in lang and len(lang[c]) < 40:
            return lang[c]
    FIX = {'crafting_shaped': 'Crafting', 'crafting_shapeless': 'Crafting (Shapeless)', 'smelting': 'Smelting',
           'campfire_cooking': 'Campfire Cooking', 'stonecutting': 'Stonecutting', 'smithing_transform': 'Smithing', 'smithing_trim': 'Armor Trimming'}
    if ns == 'minecraft' and path in FIX:
        return FIX[path]
    if rtype == 'mekanism:mek_data':
        return 'Crafting (keeps data)'
    return path.replace('/', ' ').replace('_', ' ').title()
