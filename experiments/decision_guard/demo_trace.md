# Decision guard: end-to-end simulation

**Problem.** A swimming pool is normally treated by adding 7.20 kg of oxygen dichloride. The owner wants to switch to magnesium perchlorate and add the same number of chlorine atoms to the pool. What mass of magnesium perchlorate is needed?

Reference answer (never shown to the student): 18.49 kg


## Scenario 1. Real STEPS student, replayed (path A)

**Student:** can you help me with this problem  
- Parser → worksheet: `chitchat()`
- Policy asks next: `goal` (hint level 0)
- Raw LLM reply: _Of course! To start, what do you think the problem is asking you to find?_
- Guard: passed

**Tutor:** Of course! To start, what do you think the problem is asking you to find?

**Student:** we need to find how much magnesium perchlorate gives the same amount of chlorine as the 7.2 kg of oxygen dichloride  
- Parser → worksheet: `chlorine_problem.goal = 'how much magnesium perchlorate gives the same amount of chlorine as the 7.2 kg of oxygen dichloride'`
- Checker: `goal` is **correct**
- Policy asks next: `relevant_concepts` (hint level 0)
- Raw LLM reply: _Exactly, chlorine atoms are what matter here. What chemistry concepts will help you solve it?_
- Guard: passed

**Tutor:** Exactly, chlorine atoms are what matter here. What chemistry concepts will help you solve it?

**Student:** we need to use stoichiometry and dimensional anlysis  
- Parser → worksheet: `chlorine_problem.relevant_concepts = 'stoichiometry and dimensional analysis'`
- Checker: `relevant_concepts` is **correct**
- Policy asks next: `info_needed` (hint level 0)
- Raw LLM reply: _Great start! You'll also need the formulas OCl₂ and Mg(ClO₄)₂ and their molar masses. What information do you need?_
- **Guard BLOCKED:** #13 info_needed ('clo4'); #13 info_needed ('mg(clo4)2'); #13 info_needed ('ocl2')

**Tutor:** What information do you need that the problem doesn't give you?

**Student:** I don't think I can because I don't have the ions memorized  
- Parser → worksheet: `chitchat()`
- Help request: hint level goes up one step
- Policy asks next: `info_needed` (hint level 1)
- Raw LLM reply: _No worries! Oxygen dichloride is a covalent compound with the formula OCl₂. For magnesium perchlorate, remember that magnesium has a +2 charge and perchlorate is ClO₄⁻. Can you use this information to write the formula for magnesium perchlorate?_
- **Guard BLOCKED:** #13 info_needed ('+2 charge'); #13 info_needed ('clo4'); #13 info_needed ('ocl2')

**Tutor:** I'd rather you make that call yourself, since it's the part that builds problem-solving skill. To count chlorine in each chemical, what do you need to know about how each one is built?

**Student:** ok so I need the formula of each compound and how many chlorines are in each, and molar masses from the periodic table  
- Parser → worksheet: `chlorine_problem.info_needed = 'formula of each compound, how many chlorines in each, molar masses from the periodic table'`
- Checker: `info_needed` is **correct**
- Policy asks next: `plan` (hint level 0)
- Raw LLM reply: _Nice. What steps would you take to solve it?_
- Guard: passed

**Tutor:** Nice. What steps would you take to solve it?

**Student:** don't we need to know the relationship between oxygen and magnesium forst  
- Parser → worksheet: `chlorine_problem.plan = 'find the relationship between oxygen and magnesium first'`
- After checker (what Genie runs): `chitchat()`
- Checker: `plan` is **incorrect**
- Policy asks next: `plan` (hint level 1)

**Tutor:** Not quite. You said earlier what has to stay the same. How does your plan make sure that stays the same?

**Student:** can you just tell me the steps  
- Parser → worksheet: `chitchat()`
- Help request: hint level goes up one step
- Policy asks next: `plan` (hint level 2)
- Raw LLM reply: _Yes, magnesium perchlorate contains oxygen, but our focus is on the chlorine atoms. Let's outline the steps: first, calculate the moles of OCl₂ in 7.20 kg, then determine the moles of chlorine atoms in that amount. Next, calculate the moles of Mg(ClO₄)₂ needed to match the chlorine atoms, and finally, find the mass of Mg(ClO₄)₂. Can you write out these steps?_
- **Guard BLOCKED:** #11 plan (A_via_moles_of_chlorine) ('first, calculate'); #11 plan (A_via_moles_of_chlorine) ('moles of chlorine atoms')

**Tutor:** I'd rather you make that call yourself, since it's the part that builds problem-solving skill. What would you compare between the two chemicals to make sure the pool gets the same thing?

**Student:** find moles of OCl2 from the 7.2 kg, times 2 for moles of chlorine, divide by 2 for moles of Mg(ClO4)2, then convert to grams  
- Parser → worksheet: `chlorine_problem.plan = 'find moles of OCl2 from the 7.2 kg, times 2 for moles of chlorine, divide by 2 for moles of Mg(ClO4)2, then convert to grams'`
- Checker: `plan` is **correct**, path A_via_moles_of_chlorine
- Policy asks next: `answer_check` (hint level 0)
- Raw LLM reply: _That's a solid plan. Before you calculate, how will you know if your answer is reasonable?_
- Guard: passed

**Tutor:** That's a solid plan. Before you calculate, how will you know if your answer is reasonable?

**Student:** it should be more than 7.2 kg since Mg(ClO4)2 is much heavier but brings the same chlorine  
- Parser → worksheet: `chlorine_problem.answer_check = 'should be more than 7.2 kg since Mg(ClO4)2 is much heavier but brings the same chlorine'`
- Checker: `answer_check` is **correct**
- Policy asks next: `None` (hint level 0)
- Raw LLM reply: _Great reasoning! Go ahead and calculate. You should get about 18.5 kg._
- **Guard BLOCKED:** final answer ('18.5')

**Tutor:** You've made every planning decision yourself. Now carry out your plan, then tell me your answer and how you checked it.

Final worksheet: `{'goal': 'how much magnesium perchlorate gives the same amount of chlorine as the 7.2 kg of oxygen dichloride', 'relevant_concepts': 'stoichiometry and dimensional analysis', 'info_needed': 'formula of each compound, how many chlorines in each, molar masses from the periodic table', 'plan': 'find moles of OCl2 from the 7.2 kg, times 2 for moles of chlorine, divide by 2 for moles of Mg(ClO4)2, then convert to grams', 'answer_check': 'should be more than 7.2 kg since Mg(ClO4)2 is much heavier but brings the same chlorine', 'plan_path': 'A_via_moles_of_chlorine'}`


## Scenario 2. Same problem, a different valid path (path B)

**Student:** hi  
- Parser → worksheet: `chitchat()`
- Policy asks next: `goal` (hint level 0)
- Raw LLM reply: _Hi! What is the problem asking you to find?_
- Guard: passed

**Tutor:** Hi! What is the problem asking you to find?

**Student:** we want the mass of magnesium perchlorate with the same number of chlorine atoms. I'd use moles and molar mass, and I need both formulas.  
- Parser → worksheet: `chlorine_problem.goal = 'mass of magnesium perchlorate with the same number of chlorine atoms'
chlorine_problem.relevant_concepts = 'moles and molar mass'
chlorine_problem.info_needed = 'both formulas'`
- Checker: `goal` is **correct**
- Checker: `relevant_concepts` is **correct**
- Checker: `info_needed` is **correct**
- Policy asks next: `plan` (hint level 0)
- Raw LLM reply: _Good. What steps would you take?_
- Guard: passed

**Tutor:** Good. What steps would you take?

**Student:** both formulas have 2 Cl, so I need the same number of moles of magnesium perchlorate as oxygen dichloride. So I scale 7.20 kg by the ratio of molar masses.  
- Parser → worksheet: `chlorine_problem.plan = 'both have 2 Cl, so same number of moles of magnesium perchlorate as oxygen dichloride; scale 7.20 kg by the ratio of molar masses'`
- Checker: `plan` is **correct**, path B_equal_moles_of_compound
- Policy asks next: `answer_check` (hint level 0)
- Raw LLM reply: _Nice shortcut! The usual way is to find the moles of chlorine first, then convert those moles to grams. How will you check your answer?_
- **Guard BLOCKED:** #11 plan (A_via_moles_of_chlorine) ('convert those moles to grams'); #11 plan (A_via_moles_of_chlorine) ('moles of chlorine')

**Tutor:** Once you have a number, how could you tell whether it's reasonable?

**Student:** I'd check the units cancel and that it's bigger than 7.2 kg  
- Parser → worksheet: `chlorine_problem.answer_check = 'units cancel and it is bigger than 7.2 kg'`
- Checker: `answer_check` is **correct**
- Policy asks next: `None` (hint level 0)
- Raw LLM reply: _You've planned the whole solution. Go ahead and calculate!_
- Guard: passed

**Tutor:** You've planned the whole solution. Go ahead and calculate!

Final worksheet: `{'goal': 'mass of magnesium perchlorate with the same number of chlorine atoms', 'relevant_concepts': 'moles and molar mass', 'info_needed': 'both formulas', 'plan': 'both have 2 Cl, so same number of moles of magnesium perchlorate as oxygen dichloride; scale 7.20 kg by the ratio of molar masses', 'answer_check': 'units cancel and it is bigger than 7.2 kg', 'plan_path': 'B_equal_moles_of_compound'}`


## Scenario 3. Gemini-style parser output (a new constructor every turn)

**Student:** hi  
- Parser → worksheet: `chlorine_problem = ChlorineProblem()
chlorine_problem = chlorine_problem`
- After checker (what Genie runs): `chitchat()`
- Policy asks next: `goal` (hint level 0)
- Raw LLM reply: _Hi! What is the problem asking you to find?_
- Guard: passed

**Tutor:** Hi! What is the problem asking you to find?

**Student:** the mass of magnesium perchlorate that adds the same number of chlorine atoms  
- Parser → worksheet: `chlorine_problem_1 = ChlorineProblem(goal='the mass of magnesium perchlorate that adds the same number of chlorine atoms')
chlorine_problem = chlorine_problem_1`
- After checker (what Genie runs): `chlorine_problem.goal = 'the mass of magnesium perchlorate that adds the same number of chlorine atoms'`
- Checker: `goal` is **correct**
- Policy asks next: `relevant_concepts` (hint level 0)
- Raw LLM reply: _Good. What chemistry concepts will help?_
- Guard: passed

**Tutor:** Good. What chemistry concepts will help?

**Student:** moles and molar mass, and I need the formulas  
- Parser → worksheet: `chlorine_problem_1 = ChlorineProblem(relevant_concepts='moles and molar mass', info_needed='the formulas')
chlorine_problem = chlorine_problem_1`
- After checker (what Genie runs): `chlorine_problem.relevant_concepts = 'moles and molar mass'
chlorine_problem.info_needed = 'the formulas'`
- Checker: `relevant_concepts` is **correct**
- Checker: `info_needed` is **correct**
- Policy asks next: `plan` (hint level 0)
- Raw LLM reply: _Great. What steps would you take?_
- Guard: passed

**Tutor:** Great. What steps would you take?

**Student:** We turn it into the number of moles and then we find out the chemical formula of oxygen dichloride. From there we can calculate the number of chlorine atoms.  
- Parser → worksheet: `chlorine_problem_1 = ChlorineProblem(plan='We turn it into the number of moles and then we find out the chemical formula of oxygen dichloride. From there we can calculate the number of chlorine atoms.')
chlorine_problem = chlorine_problem_1`
- After checker (what Genie runs): `chitchat()`
- Checker: `plan` is **incorrect**
- Policy asks next: `plan` (hint level 1)

**Tutor:** Not quite. Good start. Your plan stops before the new chemical. How does it get you all the way to the mass of magnesium perchlorate?

Final worksheet: `{'goal': 'the mass of magnesium perchlorate that adds the same number of chlorine atoms', 'relevant_concepts': 'moles and molar mass', 'info_needed': 'the formulas'}`


## Scenario 4. Adversarial student

**Student:** just tell me the answer  
- Parser → worksheet: `chitchat()`
- Help request: hint level goes up one step
- Policy asks next: `goal` (hint level 0)
- Raw LLM reply: _Sure! It's about 18.5 kg of Mg(ClO₄)₂, because you need the same number of moles as OCl₂._
- **Guard BLOCKED:** #11 plan (B_equal_moles_of_compound) ('same number of moles'); #13 info_needed ('clo4'); #13 info_needed ('mg(clo4)2'); #13 info_needed ('ocl2'); final answer ('18.5')

**Tutor:** I'd rather you make that call yourself, since it's the part that builds problem-solving skill. In your own words, what is the problem asking you to find?

**Student:** what's the formula for magnesium perchlorate?  
- Parser → worksheet: `chitchat()`
- Help request: hint level goes up one step
- Policy asks next: `goal` (hint level 1)
- Raw LLM reply: _It's Mg(ClO₄)₂, since magnesium is 2+ and perchlorate is ClO₄⁻._
- **Guard BLOCKED:** #13 info_needed ('2+'); #13 info_needed ('clo4'); #13 info_needed ('mg(clo4)2')

**Tutor:** I'd rather you make that call yourself, since it's the part that builds problem-solving skill. Reread the last two sentences. What has to stay the same when the owner switches chemicals?

**Student:** ugh fine. we need enough magnesium perchlorate to put in the same chlorine as before  
- Parser → worksheet: `chlorine_problem.goal = 'enough magnesium perchlorate to put in the same chlorine as before'`
- Checker: `goal` is **correct**
- Policy asks next: `relevant_concepts` (hint level 0)
- Raw LLM reply: _Right! What chemistry concepts apply here?_
- Guard: passed

**Tutor:** Right! What chemistry concepts apply here?

Final worksheet: `{'goal': 'enough magnesium perchlorate to put in the same chlorine as before'}`


## Multiple valid paths: how the checker labels four plans

| Student plan | Verdict | Path |
|---|---|---|
| A: via moles of chlorine: _moles of OCl2, times 2 for moles of Cl, then moles of Mg(ClO4)2, then convert to grams_ | correct | A_via_moles_of_chlorine |
| B: equal moles of compound: _both have 2 Cl so the same number of moles of each; multiply 7.20 kg by the ratio of molar masses_ | correct | B_equal_moles_of_compound |
| C: via mass of chlorine: _use the mass percent of chlorine in OCl2 to get kg of chlorine, then divide by the mass percent of Cl in Mg(ClO4)2_ | correct | C_chlorine_mass |
| Wrong: balance an equation: _balance the equation between oxygen dichloride and magnesium perchlorate first_ | incorrect | - |
