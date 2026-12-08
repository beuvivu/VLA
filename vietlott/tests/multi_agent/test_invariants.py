import asyncio
import copy
import itertools
import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

import numpy as np


class DistributionInvariants(unittest.TestCase):
    def test_identical_marginals_do_not_erase_mixture_dependence(self):
        from vlm.multi_agent.meta import mixture_log_prob, mixture_marginals
        from vlm.multi_agent.models import SubsetDistribution

        components = [SubsetDistribution([5, 5, -5, -5], 2),
                      SubsetDistribution([-5, -5, 5, 5], 2)]
        marginals = mixture_marginals(components, [.5, .5])
        self.assertTrue(np.allclose(marginals, [.5] * 4))
        masses = {subset: math.exp(mixture_log_prob(components, [.5, .5], subset))
                  for subset in itertools.combinations(range(4), 2)}
        self.assertAlmostEqual(sum(masses.values()), 1.0, places=12)
        self.assertGreater(masses[(0, 1)], .49)
        self.assertLess(masses[(0, 2)], .001)
        self.assertGreater(masses[(0, 1)] - 1 / 6, .3)


class MetaInvariants(unittest.TestCase):
    @staticmethod
    def oracle(logits, temperature, weights, outcome):
        subsets = list(itertools.combinations(range(len(logits[0])), len(outcome)))
        probabilities = []
        expert_probabilities = []
        for row in logits:
            masses = np.array([math.exp(sum(row[i] for i in subset) / temperature)
                               for subset in subsets])
            probabilities.append(masses / masses.sum())
            expert_probabilities.append(float(masses[subsets.index(tuple(outcome))] / masses.sum()))
        mixture = np.asarray(weights) @ np.asarray(probabilities)
        marginals = [sum(probability for subset, probability in zip(subsets, mixture) if i in subset)
                     for i in range(len(logits[0]))]
        return float(mixture[subsets.index(tuple(outcome))]), expert_probabilities, marginals

    def test_slots_are_scored_and_updated_from_the_frozen_forecast(self):
        from vlm.multi_agent.meta import MetaLearner

        meta = MetaLearner(4, 2)
        logits = [[6, 2, -2, -6], [2, 4, -4, -2], [-3, 1, 3, -1], [0, 0, 0, 0]]
        rng = np.random.default_rng(3)
        frozen = rng.random(len(meta.slots))
        frozen /= frozen.sum()
        outcome = (0, 1)
        slot_probability = np.array([self.oracle([logits[agent]], temperature, [1.], outcome)[0]
                                     for agent, temperature in meta.slots])
        mixture = float(frozen @ slot_probability)
        pending = {'weights': frozen.tolist(), 'logits': logits, 'temperature': 1., 'context': 1,
                   'public': {'mode': 'adaptive', 'marginals': [.5] * 4}}
        summary = meta.update(pending, outcome)
        self.assertAlmostEqual(summary['log_loss'], -math.log(mixture), places=12)
        self.assertAlmostEqual(summary['shadow_log_gain'], math.log(6) + math.log(mixture), places=12)
        expected = (1 - meta.share) * frozen * slot_probability / mixture + meta.share * meta.prior
        np.testing.assert_allclose(meta.weights(), expected, rtol=1e-12)
        self.assertAlmostEqual(meta.agent_weights().sum(), 1., places=12)

    def test_the_mixture_never_loses_more_than_its_bound_to_the_uniform_law(self):
        from vlm.multi_agent.meta import MetaLearner, fixed_share_bound

        meta = MetaLearner(6, 2)
        confident = [[8, 8, -8, -8, -8, -8], [-8, -8, 8, 8, -8, -8], [8, -8, 8, -8, -8, -8], [0] * 6]
        loss = 0.
        for cycle in range(400):
            outcome = (4, 5) if cycle % 2 else (3, 5)
            pending = {'weights': meta.weights().tolist(), 'logits': confident, 'temperature': 1.,
                       'context': 0, 'public': {'mode': 'adaptive', 'marginals': [1 / 3] * 6}}
            loss += meta.update(pending, outcome)['log_loss']
        self.assertLessEqual(loss - 400 * meta.uniform_log_loss, fixed_share_bound(400) + 1e-9)
        self.assertAlmostEqual(fixed_share_bound(400), math.log(2) + 399 * -math.log1p(-2e-4), places=12)
        self.assertLessEqual(loss - 400 * meta.uniform_log_loss, math.log(2) + 399 * -math.log1p(-2e-4) + 1e-9)
        self.assertGreater(meta.agent_weights()[-1], .99)

    def test_a_correct_agent_takes_the_weight_and_the_e_value_grows(self):
        from vlm.multi_agent.meta import MetaLearner
        from vlm.multi_agent.models import SubsetDistribution

        meta = MetaLearner(6, 2)
        truth = [1.5, 1., 0., 0., 0., -1.]
        logits = [truth, [0, 0, 1.5, 1.5, 0, 0], [-1, 0, 0, 0, 1, 1.5], [0] * 6]
        exact = SubsetDistribution(truth, 2)
        subsets = [(i, j) for i in range(6) for j in range(i + 1, 6)]
        mass = np.array([math.exp(exact.log_prob(s)) for s in subsets])
        rng = np.random.default_rng(11)
        for _ in range(500):
            outcome = subsets[rng.choice(len(subsets), p=mass / mass.sum())]
            pending = {'weights': meta.weights().tolist(), 'logits': logits, 'temperature': 1.,
                       'context': 0, 'public': {'mode': 'adaptive', 'marginals': exact.marginals.tolist()}}
            meta.update(pending, outcome)
        self.assertGreater(meta.agent_weights()[0], .9)
        self.assertLess(meta.temperature(), 2.)
        self.assertGreater(meta.log_e_value, math.log(20))

    def test_an_overconfident_agent_is_tempered_instead_of_discarded(self):
        from vlm.multi_agent.meta import MetaLearner
        from vlm.multi_agent.models import SubsetDistribution

        meta = MetaLearner(6, 2)
        truth = np.array([1.5, 1., 0., 0., 0., -1.])
        logits = [(8 * truth).tolist(), [0] * 6, [0] * 6, [0] * 6]
        exact = SubsetDistribution(truth, 2)
        subsets = [(i, j) for i in range(6) for j in range(i + 1, 6)]
        mass = np.array([math.exp(exact.log_prob(s)) for s in subsets])
        rng = np.random.default_rng(5)
        for _ in range(500):
            outcome = subsets[rng.choice(len(subsets), p=mass / mass.sum())]
            pending = {'weights': meta.weights().tolist(), 'logits': logits, 'temperature': 1.,
                       'context': 0, 'public': {'mode': 'adaptive', 'marginals': exact.marginals.tolist()}}
            meta.update(pending, outcome)
        best = int(np.argmax(meta.weights()))
        self.assertEqual(meta.slots[best], (0, 8.))
        self.assertGreater(meta.log_e_value, math.log(20))

    def test_evidence_accumulator_survives_diagnostic_retention_and_adverse_cycles(self):
        from vlm.multi_agent.meta import MetaLearner

        meta = MetaLearner(3, 1)
        row = [math.log(.6), math.log(.3), math.log(.1)]
        frozen = [.25 if temperature == 1. else 0. for _, temperature in meta.slots]
        pending = {'weights': frozen, 'logits': [row[:] for _ in range(4)],
                   'temperature': 1., 'context': 0,
                   'public': {'mode': 'adaptive', 'marginals': [.6, .3, .1]}}
        for _ in range(300):
            meta.update(pending, [0])
        self.assertEqual(meta.count, 300)
        self.assertLess(len(meta.records), meta.count)
        self.assertAlmostEqual(meta.log_e_value, 300 * math.log(1.8), places=9)
        self.assertTrue(meta.evidence()['adaptive_enabled'])
        for _ in range(180):
            meta.update(pending, [2])
        self.assertAlmostEqual(meta.log_e_value,
                               300 * math.log(1.8) + 180 * math.log(.3), places=9)
        self.assertFalse(meta.evidence()['adaptive_enabled'])


class EngineInvariants(unittest.IsolatedAsyncioTestCase):
    def make(self, *args, **kwargs):
        from vlm.multi_agent.engine import PredictiveEngine
        return PredictiveEngine(*args, **kwargs)

    async def train(self, engine, count, n=5):
        for cycle in range(count):
            await engine.predict(cycle)
            await engine.observe(cycle, [cycle % n, (cycle + 2) % n])

    async def test_old_feedback_replay_preserves_new_pending_forecast(self):
        engine = self.make(5, 2)
        try:
            await engine.predict(0)
            feedback = await engine.observe(0, [0, 2])
            pending = await engine.predict(1)
            self.assertEqual(await engine.observe(0, [2, 0]), feedback)
            self.assertEqual(await engine.predict(1), pending)
            with self.assertRaises(ValueError):
                await engine.observe(0, [0, 3])
            self.assertEqual(await engine.predict(1), pending)
            await engine.observe(1, [1, 4])
        finally:
            engine.close()

    async def test_same_instance_concurrency_is_idempotent(self):
        engine = self.make(5, 2)
        try:
            predictions = await asyncio.gather(*(engine.predict(0) for _ in range(8)))
            self.assertTrue(all(p == predictions[0] for p in predictions))
            feedbacks = await asyncio.gather(*(engine.observe(0, [1, 4]) for _ in range(8)))
            self.assertTrue(all(r == feedbacks[0] for r in feedbacks))
            self.assertEqual((await engine.predict(1))['evidence']['cycles_scored'], 1)
        finally:
            engine.close()

    async def test_sqlite_failure_restores_all_learned_state_before_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            engine = self.make(5, 2, str(Path(directory) / 'fault.sqlite'))
            control = self.make(5, 2)
            try:
                await self.train(engine, 7)
                await self.train(control, 7)
                pending = await engine.predict(7)
                self.assertEqual(await control.predict(7), pending)
                checkpoint = copy.deepcopy(engine.store.load())
                engine.store.connection.execute('''
                    CREATE TRIGGER reject_feedback BEFORE INSERT ON outcomes
                    BEGIN SELECT RAISE(ABORT, 'injected disk constraint'); END
                ''')
                with self.assertRaises(sqlite3.IntegrityError):
                    await engine.observe(7, [1, 3])
                self.assertEqual(engine.store.load(), checkpoint)
                self.assertIsNone(engine.store.lookup('outcomes', 7))
                self.assertEqual(await engine.predict(7), pending)
                engine.store.connection.execute('DROP TRIGGER reject_feedback')
                self.assertEqual(await engine.observe(7, [1, 3]),
                                 await control.observe(7, [1, 3]))
                self.assertEqual(await engine.predict(8), await control.predict(8))
            finally:
                engine.close()
                control.close()

    async def test_restart_matches_uninterrupted_learning_across_many_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'restart.sqlite')
            durable, control = self.make(5, 2, path), self.make(5, 2)
            try:
                for cycle in range(24):
                    prediction = await durable.predict(cycle)
                    self.assertEqual(prediction, await control.predict(cycle))
                    if cycle % 3 == 0:
                        durable.close()
                        durable = self.make(5, 2, path)
                        self.assertEqual(await durable.predict(cycle), prediction)
                    outcome = [cycle % 5, (cycle + 2) % 5]
                    self.assertEqual(await durable.observe(cycle, outcome),
                                     await control.observe(cycle, outcome))
                    if cycle % 4 == 0:
                        durable.close()
                        durable = self.make(5, 2, path)
            finally:
                durable.close()
                control.close()

    async def test_shadow_likelihood_ratio_has_conditional_uniform_mean_one(self):
        ratios = []
        deployed_masses = []
        for outcome in itertools.combinations(range(4), 2):
            engine = self.make(4, 2)
            try:
                for cycle in range(6):
                    await engine.predict(cycle)
                    await engine.observe(cycle, [0, 1])
                prediction = await engine.predict(6)
                summary = await engine.observe(6, outcome)
                self.assertEqual(prediction['mode'], 'uniform_baseline')
                self.assertAlmostEqual(summary['log_loss'], math.log(6), places=12)
                target = np.array([float(i in outcome) for i in range(4)])
                expected_brier = float(np.mean((np.array(prediction['marginals']) - target) ** 2))
                self.assertAlmostEqual(summary['brier'], expected_brier, places=12)
                ratios.append(math.exp(summary['shadow_log_gain']))
                deployed_masses.append(math.exp(-summary['log_loss']))
            finally:
                engine.close()
        self.assertAlmostEqual(sum(ratios) / len(ratios), 1, places=11)
        self.assertAlmostEqual(sum(deployed_masses), 1, places=11)
        self.assertGreater(max(ratios) - min(ratios), .1)

    async def test_public_outputs_remain_finite_and_joint_probability_coherent(self):
        engine = self.make(4, 2)
        try:
            for cycle in range(72):
                prediction = await engine.predict(cycle)
                json.dumps(prediction, allow_nan=False)
                selected = prediction['selected']
                marginals = np.asarray(prediction['marginals'])
                probability = prediction['selected_set_probability']
                self.assertEqual(len(set(selected)), 2)
                self.assertTrue(np.all((marginals >= 0) & (marginals <= 1)))
                self.assertAlmostEqual(float(marginals.sum()), 2, places=10)
                self.assertAlmostEqual(prediction['expected_matches'],
                                       float(marginals[selected].sum()), places=10)
                self.assertGreaterEqual(probability, max(0, float(marginals[selected].sum()) - 1) - 1e-10)
                self.assertLessEqual(probability, float(marginals[selected].min()) + 1e-10)
                weights = prediction['expert_weights']
                self.assertTrue(all(weight > 0 for weight in weights.values()))
                self.assertAlmostEqual(sum(weights.values()), 1, places=12)
                summary = await engine.observe(cycle, [0, 1])
                json.dumps(summary, allow_nan=False)
                self.assertGreaterEqual(summary['log_loss'], -1e-10)
                self.assertGreaterEqual(summary['brier'], 0)
                self.assertLessEqual(summary['brier'], 1)
        finally:
            engine.close()


class StoreInvariants(unittest.TestCase):
    def test_duplicate_ledger_insert_cannot_advance_checkpoint(self):
        from vlm.multi_agent.store import StateStore

        store = StateStore(':memory:', {'n': 5, 'k': 2})
        try:
            revision = store.commit(0, {'value': 'first'}, forecast={'cycle': 0, 'x': 1})
            with self.assertRaises(sqlite3.IntegrityError):
                store.commit(revision, {'value': 'must roll back'},
                             forecast={'cycle': 0, 'x': 2})
            self.assertEqual(store.load(), (revision, {'value': 'first'}))
            self.assertEqual(store.lookup('forecasts', 0), {'cycle': 0, 'x': 1})
        finally:
            store.close()


if __name__ == '__main__':
    unittest.main()
