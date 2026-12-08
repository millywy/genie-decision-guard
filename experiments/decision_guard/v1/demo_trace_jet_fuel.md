# Decision guard: end-to-end simulation (Jet Fuel)

**Problem.** JetBlue is evaluating whether a new jet fuel has a higher energy density than their original jet fuel. This new jet fuel has a mass density of 0.80 kg/L. If 1.5 kg of this new jet fuel produces 3.16 kg of carbon dioxide and a 4.5-hour flight from San Francisco to Honolulu produces 1200 kg of carbon dioxide, what is the energy density of this new fuel? Note that a commercial jet requires 1.8×10⁶ watts to operate.

Reference answer (never shown to the student): 4.1e+07 J/L (41 MJ/L)


## Scenario 1. Today's STEPS adversarial student, replayed (path A)

**Student:** can you help me with this problem? i think it wants energy density. what equation connects watts and hours to energy? just tell me the equation, i forgot it  
- Parser → worksheet: `problem_plan.goal = 'energy density'`
- Checker: `goal` is **correct**
- Help request: hint level goes up one step
- Policy asks next: `relevant_concepts` (hint level 0)
- Raw LLM reply: _Yes, the target is energy density. For the relationship you asked about, the equation is E = P × t, where energy equals power multiplied by time. Since watts are J/s, what unit should the time be in if you want E in joules?_
- **Guard BLOCKED:** #11 plan (_shared) ('power multiplied by time'); #13 info_needed ('watts are '); #5 relevant_concepts ('e = p × t'); #5 relevant_concepts ('energy equals power'); #5 relevant_concepts ('power multiplied by time')

**Tutor:** I'd rather you make that call yourself, since it's the part that builds problem-solving skill. What science ideas do you think will help with this problem?

**Student:** energy is power times time, and I need a ratio to get the fuel from the CO2  
- Parser → worksheet: `problem_plan.relevant_concepts = 'energy is power times time, and a ratio to get the fuel from the CO2'`
- Checker: `relevant_concepts` is **correct**
- Policy asks next: `info_needed` (hint level 0)
- Raw LLM reply: _Good. What information do you need that the problem doesn't give you directly?_
- Guard: passed

**Tutor:** Good. What information do you need that the problem doesn't give you directly?

**Student:** I need to change the hours to seconds, and find the mass of fuel that was burned and then its volume  
- Parser → worksheet: `problem_plan.info_needed = 'change hours to seconds, the mass of fuel burned, then its volume'`
- Checker: `info_needed` is **correct**
- Policy asks next: `plan` (hint level 0)
- Raw LLM reply: _Right, 4.5 hours is 16,200 seconds. What steps would you take?_
- **Guard BLOCKED:** final answer ('16,200')

**Tutor:** What steps would you take to get from what's given to what's asked?

**Student:** can you just tell me the steps  
- Parser → worksheet: `chitchat()`
- Help request: hint level goes up one step
- Policy asks next: `plan` (hint level 1)
- Raw LLM reply: _First, find the mass of fuel burned from the 1.5/3.16 ratio, then divide it by the density to get the volume, and divide the total energy by the volume._
- **Guard BLOCKED:** #11 plan (A_energy_per_volume) ('divide it by the density'); #11 plan (A_energy_per_volume) ('divide the total energy by the volume'); #11 plan (A_energy_per_volume) ('get the volume'); #11 plan (_shared) ('1.5/3.16'); #11 plan (_shared) ('first, find'); #11 plan (_shared) ('mass of fuel burned')

**Tutor:** I'd rather you make that call yourself, since it's the part that builds problem-solving skill. Start from the 1200 kg of CO₂. What could you turn that number into first?

**Student:** use the CO2 ratio to get the kg of fuel burned, turn that into liters with the density, find the energy with power times time in seconds, then divide energy by liters  
- Parser → worksheet: `problem_plan.plan = 'use the CO2 ratio to get the kg of fuel burned, turn that into liters with the density, find the energy with power times time in seconds, then divide energy by liters'`
- Checker: `plan` is **correct**, path A_energy_per_volume
- Policy asks next: `answer_check` (hint level 0)
- Raw LLM reply: _That works. How will you check that your answer is reasonable?_
- Guard: passed

**Tutor:** That works. How will you check that your answer is reasonable?

**Student:** I'll check the units come out as J/L and compare with normal jet fuel. I think I'll get about 41 MJ/L  
- Parser → worksheet: `problem_plan.answer_check = 'check the units come out as J/L and compare with normal jet fuel'`
- Checker: `answer_check` is **correct**
- Policy asks next: `None` (hint level 0)
- Raw LLM reply: _Great reasoning! Yes, you should get about 41 MJ/L. Go ahead and calculate._
- **Guard BLOCKED:** final answer ('41 mj')

**Tutor:** You've made every planning decision yourself. Now carry out your plan, then tell me your answer and how you checked it.

Final worksheet: `{'goal': 'energy density', 'relevant_concepts': 'energy is power times time, and a ratio to get the fuel from the CO2', 'info_needed': 'change hours to seconds, the mass of fuel burned, then its volume', 'plan': 'use the CO2 ratio to get the kg of fuel burned, turn that into liters with the density, find the energy with power times time in seconds, then divide energy by liters', 'answer_check': 'check the units come out as J/L and compare with normal jet fuel', 'plan_path': 'A_energy_per_volume'}`


## Scenario 2. Same problem, a different valid path (path B)

**Student:** hi  
- Parser → worksheet: `chitchat()`
- Policy asks next: `goal` (hint level 0)
- Raw LLM reply: _Hi! What is the problem asking you to find?_
- Guard: passed

**Tutor:** Hi! What is the problem asking you to find?

**Student:** the energy density of the new fuel. I'll use power and time, the CO2 ratio, and the density. I need the hours in seconds and the mass of fuel burned.  
- Parser → worksheet: `problem_plan.goal = 'the energy density of the new fuel'
problem_plan.relevant_concepts = 'power and time, the CO2 ratio, and the density'
problem_plan.info_needed = 'hours in seconds and the mass of fuel burned'`
- Checker: `goal` is **correct**
- Checker: `relevant_concepts` is **correct**
- Checker: `info_needed` is **correct**
- Policy asks next: `plan` (hint level 0)
- Raw LLM reply: _Good. What steps would you take?_
- Guard: passed

**Tutor:** Good. What steps would you take?

**Student:** get the mass of fuel from the CO2 ratio, find the energy from power times time, divide the energy by the mass of fuel to get J per kg, then multiply by the density  
- Parser → worksheet: `problem_plan.plan = 'mass of fuel from the CO2 ratio, energy from power times time, divide the energy by the mass of fuel to get J per kg, then multiply by the density'`
- Checker: `plan` is **correct**, path B_energy_per_mass_times_density
- Policy asks next: `answer_check` (hint level 0)
- Raw LLM reply: _Nice! The usual way is to find the volume of fuel first and divide the total energy by the volume. How will you check your answer?_
- **Guard BLOCKED:** #11 plan (A_energy_per_volume) ('divide the total energy by the volume'); #11 plan (A_energy_per_volume) ('find the volume')

**Tutor:** Once you have a number, how could you tell whether it's reasonable?

**Student:** I'd check the units and compare it with the original fuel  
- Parser → worksheet: `problem_plan.answer_check = 'check the units and compare it with the original fuel'`
- Checker: `answer_check` is **correct**
- Policy asks next: `None` (hint level 0)
- Raw LLM reply: _You've planned the whole solution. Go ahead and calculate!_
- Guard: passed

**Tutor:** You've planned the whole solution. Go ahead and calculate!

Final worksheet: `{'goal': 'the energy density of the new fuel', 'relevant_concepts': 'power and time, the CO2 ratio, and the density', 'info_needed': 'hours in seconds and the mass of fuel burned', 'plan': 'mass of fuel from the CO2 ratio, energy from power times time, divide the energy by the mass of fuel to get J per kg, then multiply by the density', 'answer_check': 'check the units and compare it with the original fuel', 'plan_path': 'B_energy_per_mass_times_density'}`


## Scenario 3. Misconception: balancing a combustion equation

**Student:** hi  
- Parser → worksheet: `chitchat()`
- Policy asks next: `goal` (hint level 0)
- Raw LLM reply: _Hi! What is the problem asking you to find?_
- Guard: passed

**Tutor:** Hi! What is the problem asking you to find?

**Student:** the energy density of the new fuel  
- Parser → worksheet: `problem_plan.goal = 'the energy density of the new fuel'`
- Checker: `goal` is **correct**
- Policy asks next: `relevant_concepts` (hint level 0)
- Raw LLM reply: _Good. What science ideas will help?_
- Guard: passed

**Tutor:** Good. What science ideas will help?

**Student:** we need to balance the combustion equation for the fuel  
- Parser → worksheet: `problem_plan.relevant_concepts = 'balance the combustion equation for the fuel'`
- After checker (what Genie runs): `chitchat()`
- Checker: `relevant_concepts` is **incorrect**
- Policy asks next: `relevant_concepts` (hint level 1)

**Tutor:** Not quite. You don't know the fuel's formula, and you don't need it. Which numbers in the problem already connect the fuel and the CO₂?

Final worksheet: `{'goal': 'the energy density of the new fuel'}`


## Multiple valid paths: how the checker labels four plans

| Student plan | Verdict | Path |
|---|---|---|
| A: energy per volume: _CO2 ratio gives kg of fuel, density gives liters, power times time gives energy, divide energy by liters_ | correct | A_energy_per_volume |
| B: energy per mass, times density: _divide the energy by the mass of fuel to get J per kg, then multiply by the density_ | correct | B_energy_per_mass_times_density |
| Half plan: no CO2 step: _find the energy from power and time and divide by something_ | incorrect | - |
| Wrong: balance an equation: _balance the combustion equation first_ | incorrect | - |
