import math
import unittest
from matchpulse.numerics import Adam,Dense,bernoulli,gaussian_interval
from matchpulse.contracts import ContractError


class Gradients(unittest.TestCase):
    def test_optimizer_clipping_preserves_finite_extreme_gradient_direction(self):
        ordinary, extreme = Adam(2), Adam(2)
        first, second = [0.0, 0.0], [0.0, 0.0]
        self.assertEqual(ordinary.update(first, [3.0, 4.0]), 5.0)
        self.assertAlmostEqual(extreme.update(second, [3e200, 4e200]) / 5e200, 1.0)
        for x, y in zip(first + ordinary.m + ordinary.v, second + extreme.m + extreme.v):
            self.assertAlmostEqual(x, y, places=14)
        self.assertAlmostEqual(Adam(2).update([0.0, 0.0], [3e-250, 4e-250]) / 5e-250, 1.0)
        rejected = Adam(2)
        with self.assertRaises(ContractError):
            rejected.update([0.0, 0.0], [float("inf"), float("nan")])
        self.assertEqual(rejected.step, 0)

    def test_analytic_network_against_finite_difference(self):
        m=Dense(3,4,2,17);x=[.2,-.4,.5]
        output,h=m.forward(x);g=m.gradient(x,h,[.4,-.8])
        eps=1e-6
        for i in range(len(g)):
            old=m.parameters[i]
            m.parameters[i]=old+eps;y1=m.forward(x)[0]
            m.parameters[i]=old-eps;y2=m.forward(x)[0]
            m.parameters[i]=old
            numeric=sum(a*(b-c)/(2*eps) for a,b,c in zip([.4,-.8],y1,y2))
            self.assertAlmostEqual(g[i],numeric,places=7)

    def test_bernoulli_preserves_small_loss_and_gradient_for_correct_extreme_logits(self):
        expected = math.log1p(math.exp(-80))
        for logit, target, sign in ((80, 1, -1), (-80, 0, 1)):
            with self.subTest(logit=logit, target=target):
                loss, slope = bernoulli(logit, target)
                self.assertGreater(loss, 0)
                self.assertAlmostEqual(loss / expected, 1.0, places=14)
                self.assertAlmostEqual(slope / expected, sign, places=14)
        self.assertEqual(bernoulli(80, 0), (80.0, 1.0))
        self.assertEqual(bernoulli(-80, 1), (80.0, -1.0))

    def test_censor_likelihood_gradient(self):
        for lower,upper in [(1.,1.),(.3,1.7),(None,1.2),(.7,None)]:
            loss,g=gaussian_interval(.6,-.3,lower,upper)
            for i in range(2):
                a=[.6,-.3];b=a.copy();a[i]+=1e-6;b[i]-=1e-6
                diff=(gaussian_interval(*a,lower,upper)[0]-gaussian_interval(*b,lower,upper)[0])/2e-6
                self.assertAlmostEqual(diff,g[i],places=5)

    def test_clipped_censor_objective_and_gradient_agree(self):
        # Beyond the fitted sigma bound the objective is constant in log_sigma.
        for log_sigma in (-6., 6.):
            loss, g = gaussian_interval(.3, log_sigma, .5, .5)
            self.assertTrue(math.isfinite(loss))
            self.assertEqual(g[1], 0.0)
            plus = gaussian_interval(.3, log_sigma + 1e-5, .5, .5)[0]
            minus = gaussian_interval(.3, log_sigma - 1e-5, .5, .5)[0]
            self.assertEqual(plus, minus)
        # If tiny mass is floored, both returned gradients must be zero.
        loss, g = gaussian_interval(0., 0., 8., 9.)
        self.assertAlmostEqual(loss, -math.log(1e-14))
        self.assertEqual(g, [0.0, 0.0])
        for mu, sigma in [(1e-5,0.),(-1e-5,0.),(0.,1e-5),(0.,-1e-5)]:
            self.assertEqual(gaussian_interval(mu, sigma, 8., 9.)[0], loss)

    def test_learning_and_checkpoint_resume(self):
        m=Dense(1,4,1,3);before=m.parameters.copy()
        for _ in range(100):
            for x,y in [([-1.],0.),([1.],1.)]:
                m.fit_one(x,lambda o:(bernoulli(o[0],y)[0],[bernoulli(o[0],y)[1]]))
        self.assertNotEqual(before,m.parameters)
        self.assertLess(bernoulli(m.forward([-1.])[0][0],0)[0],.1)
        r=Dense.restore(m.state());self.assertEqual(m.forward([.5]),r.forward([.5]))
        loss=lambda o:(o[0]**2,[2*o[0]])
        m.fit_one([.3],loss);r.fit_one([.3],loss)
        self.assertEqual(m.parameters,r.parameters)

    def test_censor_likelihood_rejects_nonfinite_parameters_and_bounds(self):
        for args in [(float("nan"), 0., .1, .2), (0., float("nan"), .1, .2),
                     (0., 0., float("nan"), .2), (0., 0., .1, float("inf")),
                     (float("inf"), 0., None, .2)]:
            with self.subTest(args=args), self.assertRaises(ContractError):
                gaussian_interval(*args)

    def test_invalid_objective_and_optimizer_inputs_do_not_mutate_state(self):
        for logit in (math.nan, math.inf, -math.inf, True, "bad"):
            with self.subTest(logit=logit), self.assertRaises(ContractError):
                bernoulli(logit, 1)
        for rate in (math.nan, math.inf, -0.1, 0.0, 1.1, True):
            with self.subTest(rate=rate), self.assertRaises(ContractError):
                Adam(2, rate)
        model = Adam(2)
        model.update([0., 0.], [1., -2.])
        before = model.state()
        for bad in (math.nan, math.inf, -math.inf):
            parameters = [1., bad]
            with self.subTest(parameter=bad), self.assertRaises(ContractError):
                model.update(parameters, [1., 2.])
            self.assertEqual(model.state(), before)
            self.assertEqual(parameters[0], 1.)
