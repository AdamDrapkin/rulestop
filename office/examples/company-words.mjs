// The words a made-up company is put together from. Names are made of two halves and belong to nobody; the towns are real.
const HALF = ['al', 'bre', 'cor', 'da', 'el', 'fen', 'gar', 'hal', 'is', 'jo', 'kel', 'lor', 'mar', 'nev', 'or', 'per', 'quin', 'ros', 'sel', 'tam'];
export const NAMES = HALF.flatMap((a) => ['bin', 'dra', 'fo', 'gwyn', 'ka', 'lo', 'mi', 'ric', 'vi', 'zan'].map((b) => a + b));
export const TOWNS = ['Pella', 'Astoria', 'Galena', 'Bozeman', 'Beaufort', 'Marfa', 'Ithaca', 'Moab', 'Duluth', 'Taos'];

const lead = ['Plan the work of the crew', 'Look over the finished work', 'Hand out the jobs of the day', 'Write the crew\'s notes'];
const desk = ['Sort the new requests', 'Answer the simulated letters', 'Write the list of calls', 'Put the requests in order'];
const money = ['Check the invoices', 'Add up the costs of the week', 'Match the payments to the jobs', 'Write the budget notes'];
const auditor = ['Check the finished tickets', 'Compare the rules with the log', 'Read the decisions of the week', 'Look for work without proof'];
export const OFFICE = { lead, desk, money, auditor };
const rules = (own) => ['Never write to a customer without asking me', own, 'Every finished ticket says what showed it works'];

// verbs, things and places make 400 different titles; crews are the rooms the builders sit in, at most five
export const KINDS = {
  plumber: {
    names: ['Copper Finch', 'Blue Washer', 'Quiet Pipe', 'Bright Elbow'], noun: 'Plumbing', crews: ['Repairs', 'New pipes', 'Heating', 'Drains', 'Estimates'],
    verbs: ['Estimate', 'Plan', 'Write up', 'Check'],
    things: ['the leaking tap', 'the new shower', 'the water heater', 'the blocked drain', 'the radiator', 'the garden tap', 'the kitchen sink', 'the pressure valve', 'the sump pump', 'the old pipes'],
    places: ['in the school', 'at the corner shop', 'in the town hall', 'at the library', 'in the boat house', 'at the mill', 'in the greenhouse', 'at the theater', 'in the sports hall', 'at the station'],
    stuck: ['The part is out of stock', 'Nobody has the key to the cellar', 'The water cannot be turned off before Monday'], fails: ['The seal did not hold in the test', 'The measured length was wrong'],
    questions: ['Do we take jobs on Sunday?', 'Which supplier do we use for valves?'], decisions: ['Every estimate shows the parts and the hours.', 'Heating jobs come before new pipes in winter.', 'Old pipes are photographed before work starts.'],
    rules: rules('Never order parts above the approved limit'), stops: ['an order for parts was above the approved limit', 'a letter to a customer was not approved'],
  },
  software: {
    names: ['Paper Kite', 'Tall Kettle', 'Green Comma', 'North Button'], noun: 'Software', crews: ['Screens', 'Services', 'Testing', 'Help pages', 'Tools'],
    verbs: ['Build', 'Fix', 'Check', 'Write up'],
    things: ['the sign-up form', 'the search box', 'the invoice page', 'the export button', 'the settings screen', 'the reminder mail', 'the date picker', 'the photo upload', 'the price table', 'the start page'],
    places: ['for the phone', 'for the web shop', 'for new customers', 'for the team view', 'for slow networks', 'for screen readers', 'for the spring release', 'for the test site', 'for large lists', 'for the help desk'],
    stuck: ['The test site is down', 'Two tickets change the same file', 'The design is not decided'], fails: ['Two tests stayed red', 'The page took too long to open'],
    questions: ['Do we keep the old start page for a month?', 'Which browsers do we still support?'], decisions: ['Every change has a test.', 'Releases go out on Tuesdays only.', 'The phone view comes first.'],
    rules: rules('Never push to the main branch on your own'), stops: ['a push to the main branch had no yes', 'a delete reached outside the project'],
  },
  clinic: {
    names: ['Willow Step', 'Open Window', 'Calm Harbor', 'Green Door'], noun: 'Clinic', crews: ['Appointments', 'Supplies', 'Leaflets', 'Rota', 'Rooms'],
    verbs: ['Plan', 'Write up', 'Check', 'Update'],
    things: ['the opening hours', 'the supply list', 'the flu leaflet', 'the staff rota', 'the waiting room sign', 'the cleaning plan', 'the phone script', 'the first-visit form', 'the parking note', 'the holiday plan'],
    places: ['for the front door', 'for next month', 'for the children\'s corner', 'for the web page', 'for the new wing', 'for the night team', 'for the open day', 'for the winter', 'for the second floor', 'for new staff'],
    stuck: ['The printer has no paper of that size', 'Two people are down for the same shift', 'The supplier has not answered'], fails: ['The form did not fit on one page', 'The plan left one shift empty'],
    questions: ['Do we open late on Thursdays?', 'Who signs the new leaflet?'], decisions: ['No health advice is written by an agent.', 'Every leaflet is read by two people.', 'The rota is fixed two weeks ahead.'],
    rules: rules('Never write health advice'), stops: ['a leaflet held health advice', 'a letter to a customer was not approved'],
  },
  shipping: {
    names: ['Long Tide', 'Brass Anchor', 'Red Pallet', 'Slow Heron'], noun: 'Shipping', crews: ['Routes', 'Loading', 'Customs papers', 'Tracking', 'Fleet'],
    verbs: ['Plan', 'Book', 'Check', 'Write up'],
    things: ['the morning load', 'the cold crate', 'the return trip', 'the pallet count', 'the customs form', 'the harbor slot', 'the fuel stop', 'the spare truck', 'the label run', 'the weekend route'],
    places: ['to the north depot', 'to the river port', 'to the paper mill', 'to the fruit market', 'to the furniture hall', 'to the island ferry', 'to the rail yard', 'to the book store', 'to the tile works', 'to the south depot'],
    stuck: ['The harbor slot was given away', 'The form lacks a weight', 'The road over the pass is closed'], fails: ['The load was over the weight limit', 'The label did not scan'],
    questions: ['Do we take loads below one pallet?', 'Which ferry do we book in bad weather?'], decisions: ['Cold crates leave first.', 'No load leaves without its papers.', 'A late truck is told to the front desk within the hour.'],
    rules: rules('Never book a carrier above the approved limit'), stops: ['a booking was above the approved limit', 'a letter to a customer was not approved'],
  },
};
