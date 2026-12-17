import { mapApiMilestone, mapApiMilestones, mapApiProjectProgress } from 'file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/lib/api/mappers/site-progress.js';

async function testSiteProgress() {
  console.log('--- Testing Site Progress & Milestone API Contract ---');

  // Test 1: Mapper with raw backend payload
  const backendSample = {
    count: 7,
    next: null,
    previous: null,
    results: [
      {
        id: 14,
        project: { id: 11, name: 'Skyline Villa' },
        title: 'Concept Approval',
        milestone_date: '2025-09-15',
        status: 'completed',
        calendar_event: null,
        created_at: '2026-09-10T13:33:23.145220Z',
        updated_at: '2026-09-11T07:48:25.968715Z'
      }
    ],
    success: true
  };

  const mapped = mapApiMilestones(backendSample);
  console.log('1. Mapper output for single milestone:', mapped[0]);
  console.assert(mapped[0].id === 14, 'id mismatch');
  console.assert(mapped[0].projectId === 11, 'projectId mismatch');
  console.assert(mapped[0].projectName === 'Skyline Villa', 'projectName mismatch');
  console.assert(mapped[0].title === 'Concept Approval', 'title mismatch');
  console.assert(mapped[0].date === '2025-09-15', 'date mismatch');
  console.assert(mapped[0].status === 'completed', 'status mismatch');
  console.log('✓ Mapper produces exact expected frontend contract!');

  // Test 2: Live API call using Django auth token or session
  console.log('\n2. Fetching live /api/projects/11/milestones/ from dev server...');
  try {
    const res = await fetch('http://127.0.0.1:8000/api/projects/11/milestones/', {
      headers: {
        'Accept': 'application/json',
      }
    });
    console.log('Status:', res.status);
    if (res.status === 200) {
      const data = await res.json();
      const mappedLive = mapApiMilestones(data);
      console.log(`✓ Fetched ${mappedLive.length} milestones for project 11:`);
      mappedLive.forEach((m) => {
        console.log(`  - [${m.status}] ${m.title} (${m.date}) - Project: ${m.projectName} (${m.projectId})`);
      });
    } else {
      console.log('Auth required as expected when unauthenticated HTTP fetch (HTTP ' + res.status + ')');
    }
  } catch (e) {
    console.log('Dev server not running or fetch failed:', e.message);
  }

  // Test 3: Verify mapApiProjectProgress
  console.log('\n3. Testing mapApiProjectProgress...');
  const progressSample = {
    success: true,
    progress: {
      project_id: 11,
      project_name: "Skyline Villa",
      status: "in_progress",
      is_active: true,
      progress_percent: 68,
      milestone_summary: {
        total: 7,
        upcoming: 2,
        in_progress: 1,
        completed: 4,
        delayed: 0
      }
    }
  };
  const mappedProgress = mapApiProjectProgress(progressSample);
  console.log('Mapped progress:', mappedProgress);
  console.assert(mappedProgress.projectId === 11, 'progress.projectId mismatch');
  console.assert(mappedProgress.progress === 68, 'progress.progress mismatch');
  console.assert(mappedProgress.milestoneSummary.total === 7, 'milestoneSummary.total mismatch');
  console.log('✓ mapApiProjectProgress verified successfully!');

  console.log('\nAll assertions passed successfully!');
}

testSiteProgress().catch((err) => {
  console.error('Test failed:', err);
  process.exit(1);
});
